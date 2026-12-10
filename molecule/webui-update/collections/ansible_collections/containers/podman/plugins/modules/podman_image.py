#!/usr/bin/python
# Stub of containers.podman.podman_image for the molecule/webui-update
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
# The pull operation also returns the real module's result shape — `image`:
# a list of image inspect dicts carrying the fixed fake digest STUB_IMAGE_ID
# — so the playbook's post-run verification can match the served container's
# Image against the image the play pulled (design D3.1).
#
# Control environment variables (the scenario's converge playbook sets them
# per case, mirroring the stub-backed scenarios' MOLECULE_STUB_* knobs):
#
#   WEBUI_STUB_JOURNAL    journal file path (required).
#   WEBUI_STUB_ABSENT     comma-separated object kinds that do not exist
#                         ("container", "image"). When "image" is listed,
#                         the absent operation reports success without
#                         change — the real collection's not-found semantics
#                         the playbook relies on (design D2,
#                         T-WEBUI-PODMAN-UPDATE-002).
#   WEBUI_STUB_FAIL_PULL  when set, the pull operation fails — the
#                         honest-failure contract (T-WEBUI-PODMAN-UPDATE-003).
#
# The journal operation derives from the module's state: absent to absent,
# present to pull. The present-to-pull mapping is design D5: the playbook's
# "Pull latest image" task is `state: present` (the real collection rejects
# the `source: pull` parameter it used to carry), and its preceding
# remove-image task guarantees the image is absent, so the pull fetches the
# fresh latest image. States the playbook does not use are rejected by the
# argument spec rather than silently mis-modelled.

import json
import os

from ansible.module_utils.basic import AnsibleModule

# The fixed fake image ID the pull operation reports as the pulled image's
# inspect `Id` (bare sha256 hex, the way podman reports it). The info stub
# (podman_container_info.py) defines the same literal as the served
# container's `Image`; the stubs are standalone entrypoints, so the pair is
# kept in sync by review (design D3.1).
STUB_IMAGE_ID = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

# The journal operation per module state. The stub models only the states
# update_webui_podman.yml's sequence uses; anything else fails at argument
# validation.
STATE_OPERATIONS = {
    "absent": "absent",
    "present": "pull",
}


def _env_flag(name):
    """True when the control env var is set to a truthy value."""
    value = os.environ.get(name, "")
    return value != "" and value.lower() not in ("0", "false", "no")


def main():
    module = AnsibleModule(
        argument_spec=dict(
            name=dict(type="str", required=True),
            state=dict(type="str", default="present", choices=list(STATE_OPERATIONS)),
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
        "module": "podman_image",
        "operation": operation,
        "args": params,
    }
    with open(journal_path, "a") as journal:
        journal.write(json.dumps(entry, sort_keys=True) + "\n")

    # Injected failure (design D3): the pull operation fails when the
    # scenario asks for it — the play must report the failure honestly
    # (design D2), never swallow it.
    if operation == "pull" and _env_flag("WEBUI_STUB_FAIL_PULL"):
        module.fail_json(
            msg="webui-update stub: injected failure for the image pull "
            "operation (WEBUI_STUB_FAIL_PULL)"
        )

    # Not-found semantics (design D2): when the control env var marks the
    # image absent, the absent operation reports success without change,
    # the way the real collection does for a not-present image. A pull
    # proceeds regardless — pulling a not-yet-present image is the normal
    # path (T-WEBUI-PODMAN-UPDATE-002).
    absent_kinds = {
        kind.strip()
        for kind in os.environ.get("WEBUI_STUB_ABSENT", "").split(",")
        if kind.strip()
    }
    if "image" in absent_kinds and operation == "absent":
        module.exit_json(
            changed=False,
            name=params["name"],
            operation=operation,
            msg="webui-update stub: image not present; no-op success",
        )

    result = {
        "changed": True,
        "name": params["name"],
        "operation": operation,
    }
    # The real module's pull result carries the pulled image's inspect data
    # under `image` — a list of image inspect dicts (the collection's RETURN
    # docs; job 332's live stdout confirmed the shape). The playbook's
    # post-run verification reads the pulled image's Id from here (design
    # D1/D3.1). Only the pull operation carries it: an absent operation
    # removed the image, so there is nothing to report. The stub models the
    # two inspect fields the scenario consumes; the real inspect carries
    # more (see the vendored module's RETURN block).
    if operation == "pull":
        result["image"] = [
            {
                "Id": STUB_IMAGE_ID,
                "RepoTags": [params["name"]],
            },
        ]
    module.exit_json(**result)


if __name__ == "__main__":
    main()
