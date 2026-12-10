#!/usr/bin/python
# Stub of containers.podman.podman_container_info for the molecule/webui-update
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
#   WEBUI_STUB_JOURNAL       journal file path (required).
#   WEBUI_STUB_FAIL_VERIFY   injects a post-run verification failure state
#                            for the playbook's verification asserts to fail
#                            on (design D3.2):
#                              "1"       the open-webui container reports
#                                        State.Running false — the
#                                        crash-looped shadow state the
#                                        December 2026 defect produced
#                                        (T-WEBUI-PODMAN-UPDATE-006);
#                              "missing" the container info call returns no
#                                        containers — the wrong-store state
#                                        (T-WEBUI-PODMAN-UPDATE-007);
#                              "stale"   a running container whose Image
#                                        differs from the pulled image's Id
#                                        (T-WEBUI-PODMAN-UPDATE-008).
#                            Any other value fails the stub loudly instead
#                            of being silently treated as the default.
#
# By default the stub reports one running container — Name open-webui,
# State.Running true, Image the same fixed fake digest STUB_IMAGE_ID the
# podman_image stub's pull operation reports — so the playbook's
# verification passes in the steady-state cases (T-WEBUI-PODMAN-UPDATE-001,
# -002, -005). The real module's `name` argument is a list of str; the
# playbook passes the scalar and AnsibleModule wraps it, so the journal
# records the list (T-WEBUI-PODMAN-UPDATE-005 asserts it).

import json
import os

from ansible.module_utils.basic import AnsibleModule

# The fixed fake image ID the stub reports as the served container's `Image`.
# The podman_image stub (podman_image.py) defines the same literal as its
# pull operation's image inspect `Id`; the stubs are standalone entrypoints,
# so the pair is kept in sync by review (design D3.1).
STUB_IMAGE_ID = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"

# A second, different fixed fake image ID for the WEBUI_STUB_FAIL_VERIFY=stale
# mode: the container reports this ID while the play pulled STUB_IMAGE_ID, so
# the playbook's Image-vs-Id assert fails on the rendered difference
# (T-WEBUI-PODMAN-UPDATE-008).
STUB_STALE_IMAGE_ID = "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789"

# The injected verification-failure modes the control env var accepts.
FAIL_VERIFY_MODES = ("1", "missing", "stale")


def main():
    module = AnsibleModule(
        argument_spec=dict(
            # The real 1.21.2 module declares `name` as a list of str (the
            # playbook passes the scalar open-webui and AnsibleModule wraps
            # it); the stub requires it because every info call in the play
            # names its target.
            name=dict(type="list", elements="str", required=True),
        ),
    )
    params = module.params

    # Journal the call before acting on it: a call that is about to drive a
    # verification failure is still journaled, so the journal shows the info
    # operation as the last one when the play's assert fails on it.
    journal_path = os.environ.get("WEBUI_STUB_JOURNAL", "")
    if not journal_path:
        module.fail_json(
            msg="WEBUI_STUB_JOURNAL is not set: the webui-update stub "
            "journals every podman call; without a journal path this run "
            "would be invisible to verify.yml"
        )
    entry = {
        "module": "podman_container_info",
        "operation": "info",
        "args": params,
    }
    with open(journal_path, "a") as journal:
        journal.write(json.dumps(entry, sort_keys=True) + "\n")

    # The default state (design D3.2): one running container on the image
    # the play pulled. The real module's not-present-name path returns
    # containers: [] (get_containers_facts returns [] on "no such"); the
    # "missing" mode below models that for the wrong-store failure.
    container = {
        "Name": "open-webui",
        "Image": STUB_IMAGE_ID,
        "State": {"Running": True},
    }

    mode = os.environ.get("WEBUI_STUB_FAIL_VERIFY", "")
    if mode == "1":
        # The crash-looped shadow state: present but not running.
        container["State"]["Running"] = False
    elif mode == "missing":
        # The wrong-store state: no such container in this store.
        container = None
    elif mode == "stale":
        # Running, but on an image this play did not pull.
        container["Image"] = STUB_STALE_IMAGE_ID
    elif mode != "":
        module.fail_json(
            msg="webui-update stub: WEBUI_STUB_FAIL_VERIFY=%r is not one "
            "of %s; refusing to model an unknown verification state"
            % (mode, ", ".join(repr(m) for m in FAIL_VERIFY_MODES))
        )

    containers = [] if container is None else [container]
    module.exit_json(changed=False, containers=containers)


if __name__ == "__main__":
    main()