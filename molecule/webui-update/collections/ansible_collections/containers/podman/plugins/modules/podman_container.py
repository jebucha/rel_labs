#!/usr/bin/python
# Stub of containers.podman.podman_container for the molecule/webui-update
# scenario (design D3). The scenario puts this collection first on
# ANSIBLE_COLLECTIONS_PATH (converge.yml's nested ansible-playbook runs), so
# its FQCN shadows the real containers.podman collection — the real module
# would need podman, a target host, and root; this stub needs none of them.
#
# Every call is appended to a journal file as one JSON line —
# {"module": ..., "operation": ..., "args": ...} — so the scenario's
# verify.yml can assert the playbook's call sequence and arguments
# (T-WEBUI-PODMAN-UPDATE-001 through -008). The journal path comes from the
# WEBUI_STUB_JOURNAL environment variable; the stub refuses to run without
# it, so a shadow miss or a missing env var surfaces as a loud failure
# instead of a silently empty journal (design D3's risk note).
#
# Control environment variables (the scenario's converge playbook sets them
# per case, mirroring the stub-backed scenarios' MOLECULE_STUB_* knobs):
#
#   WEBUI_STUB_JOURNAL     journal file path (required).
#   WEBUI_STUB_ABSENT      comma-separated object kinds that do not exist
#                          ("container", "image"). When "container" is
#                          listed, the absent operation reports success
#                          without change — the real collection's not-found
#                          semantics the playbook relies on (design D2,
#                          T-WEBUI-PODMAN-UPDATE-002).
#   WEBUI_STUB_FAIL_START  when set, the start operation fails — the
#                          honest-failure contract (T-WEBUI-PODMAN-UPDATE-004).
#
# The journal operation derives from the module's state: absent to absent,
# started to start. States update_webui_podman.yml does not use are rejected
# by the argument spec rather than silently mis-modelled. (The playbook's
# former `state: stopped` task was removed per design D2's revision: the
# real collection fails it on a missing container without an image, and the
# remove task's default force delete covers the running case.)

import json
import os

from ansible.module_utils.basic import AnsibleModule

# The journal operation per module state. The stub models only the states
# update_webui_podman.yml's sequence uses (its start task relies on the
# real module's default, started); anything else fails at argument
# validation.
STATE_OPERATIONS = {
    "absent": "absent",
    "started": "start",
}


def _env_flag(name):
    """True when the control env var is set to a truthy value."""
    value = os.environ.get(name, "")
    return value != "" and value.lower() not in ("0", "false", "no")


def main():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type="str", required=True),
            state=dict(type="str", default="started", choices=list(STATE_OPERATIONS)),
            image=dict(type="str"),
            volumes=dict(type="list", elements="str"),
            restart_policy=dict(type="str"),
            network_mode=dict(type="str"),
        ),
    )
    params = module.params
    operation = STATE_OPERATIONS[params["state"]]

    # Journal the call before acting on it: a call that is about to fail
    # (injected failure) is still journaled, so the journal shows exactly
    # which operation the play reached before it failed.
    journal_path = os.environ.get("WEBUI_STUB_JOURNAL", "")
    if not journal_path:
        module.fail_json(
            msg="WEBUI_STUB_JOURNAL is not set: the webui-update stub "
            "journals every podman call; without a journal path this run "
            "would be invisible to verify.yml"
        )
    entry = {
        "module": "podman_container",
        "operation": operation,
        "args": params,
    }
    with open(journal_path, "a") as journal:
        journal.write(json.dumps(entry, sort_keys=True) + "\n")

    # Injected failure (design D3): the start operation fails when the
    # scenario asks for it — the play must report the failure honestly
    # (design D2), never swallow it.
    if operation == "start" and _env_flag("WEBUI_STUB_FAIL_START"):
        module.fail_json(
            msg="webui-update stub: injected failure for the container "
            "start operation (WEBUI_STUB_FAIL_START)"
        )

    # Not-found semantics (design D2): when the control env var marks the
    # container absent, the absent operation reports success without change,
    # the way the real collection does for a not-present object.
    # A start against the absent container proceeds — the missing case ends
    # with a freshly created, started container (T-WEBUI-PODMAN-UPDATE-002).
    absent_kinds = {
        kind.strip()
        for kind in os.environ.get("WEBUI_STUB_ABSENT", "").split(",")
        if kind.strip()
    }
    if "container" in absent_kinds and operation == "absent":
        module.exit_json(
            changed=False,
            name=params["name"],
            operation=operation,
            msg="webui-update stub: container not present; no-op success",
        )

    module.exit_json(changed=True, name=params["name"], operation=operation)


if __name__ == "__main__":
    main()
