# Tasks

## 1. Inventory correction

Spec context: the `webui` group the playbook targets; design "Inventory fix".

- [x] 1.1 In `inventory/hosts.yml`, add the `webui` group with the single host `beast.johnbuchanan.net` and `ansible_host: 192.168.1.239`, matching the `rocky` group's entry for the same host (the repo file had no `webui` group at the base commit; `.net` is the name the `rocky` and `vm_hosts` groups use). Verify: `ansible-inventory -i inventory/hosts.yml --graph` shows the `webui` group with exactly one host resolving to the same name and address as the `rocky` entry.

## 2. Playbook error semantics and the `webui-update` scenario

Design D2/D3; spec `webui-podman-update` (T-WEBUI-PODMAN-UPDATE-001..004).

- [x] 2.1 Delete the play-level `ignore_errors: true` from `update_webui_podman.yml` (design D2: the remove tasks tolerate missing objects, so no `failed_when` replaces it; the separate stop task is dropped in task 6.1), and fix the pull task's invalid `source: pull` parameter to `state: present` (design D5: the real collection rejects `source`; the preceding remove-image task guarantees the image is absent, so `state: present` pulls a fresh `latest`). Verify: `ansible-playbook update_webui_podman.yml --syntax-check` passes, the play declares no `ignore_errors`, and the pull task declares no `source`; the behavioral checks are tasks 2.4 and 2.5.
- [x] 2.2 Create the stub `containers.podman` collection under `molecule/webui-update/collections/`: stub `podman_container` and `podman_image` modules that append each call (operation — `stop`/`absent`/`pull`/`start` — and arguments) as a JSON line to a journal file whose path comes from an environment variable, emulate the real collection's not-found semantics (`state: stopped`/`absent` on a missing object report success without change when the control env var marks the object absent), and fail the `pull`/`start` operation when `WEBUI_STUB_FAIL_PULL`/`WEBUI_STUB_FAIL_START` is set (the `stop` operation was later dropped in task 6.2). The journal operation derives from the module's `state` (`podman_container`: `stopped` to `stop`, `absent` to `absent`, `started` to `start`; `podman_image`: `absent` to `absent`, `present` to `pull` per design D5). Verify: `rm -f /tmp/webui-stub.jsonl; WEBUI_STUB_JOURNAL=/tmp/webui-stub.jsonl ANSIBLE_COLLECTIONS_PATH=molecule/webui-update/collections ansible localhost -m containers.podman.podman_image -a 'name=x state=absent' && cat /tmp/webui-stub.jsonl` runs the stub (a JSON journal line with `"module": "podman_image"` appears) instead of the real collection.
- [x] 2.3 Add the `molecule/webui-update/` scenario (`molecule.yml` on the default driver with `managed: false`, `ANSIBLE_COLLECTIONS_PATH` prepend for the stub collection, `converge.yml` running the real `update_webui_podman.yml` against `localhost`-aliased `webui`-group targets for the present-container/image case and the missing-container/image case, capturing each case's journal to a state file, `verify.yml` asserting T-WEBUI-PODMAN-UPDATE-001 and -002). Verify: `molecule test -s webui-update` exits 0 with the present-case journal showing container-remove, image-remove, pull, start in order (the separate stop step was dropped in task 6.2) and the start carrying the `open-webui:/app/backend/data` volume, `restart_policy=always`, and host network mode, and the missing-case converge succeeding with pull and start still executed.
- [x] 2.4 Add the pull-failure contract to the scenario (design D3, `exhaust` precedent): a converge play run with `WEBUI_STUB_FAIL_PULL` set that expects the play to fail, and its `verify.yml` assertion. Verify: `molecule test -s webui-update` exits 0 and T-WEBUI-PODMAN-UPDATE-003 asserts the failed-pull journal shows no subsequent container start.
- [x] 2.5 Add the start-failure contract: same pattern with `WEBUI_STUB_FAIL_START`. Verify: `molecule test -s webui-update` exits 0 and T-WEBUI-PODMAN-UPDATE-004's expected-failure converge fails at the start task.

## 3. `update_webui_podman` job template

Design D1; spec `ascender-control-plane-objects` (T-ASCENDER-CONTROL-PLANE-OBJECTS-007, -008).

- [x] 3.1 Add a fourth `ctrliq.ascender.job_template` task to `ascender_as_code.yml`: name `update_webui_podman`, `job_type: run`, organization `20031`, project `rel_labs`, inventory `20031 Inventory`, playbook `update_webui_podman.yml`, `credentials: [ascender_machine_key]`, `allow_simultaneous: false`, `ask_job_type_on_launch: true`. Verify: `ansible-playbook ascender_as_code.yml --syntax-check` passes.
- [x] 3.2 Extend `molecule/default/verify.yml` with the new template's full-field assertion (T-ASCENDER-CONTROL-PLANE-OBJECTS-007) and confirm the idempotence step covers the new template task (T-ASCENDER-CONTROL-PLANE-OBJECTS-008). Verify: `molecule test -s default` exits 0, including the built-in idempotence step reporting zero changed tasks.

## 4. Integration check

- [x] 4.1 Run the full local suite and confirm green (integration smoke check — it maps to the full spec set rather than a single requirement). Verify: `molecule test -s default`, `-s exhaust`, `-s vm-contract`, `-s rust-update`, and `-s webui-update` each exit 0.

## 5. Documentation

- [x] 5.1 Update the docs and comments that enumerate job templates, playbooks, and scenarios: `README.md` (the template list gains `update_webui_podman` and its counts, the playbook list gains `update_webui_podman.yml`, the test matrix gains `webui-update` and its local-scenario count), `AGENTS.md` (the Molecule section's scenario list and scope sentence gain `webui-update`), and the covered-test-ID comments in `molecule/default/molecule.yml` and `molecule/default/verify.yml` (gain T-ASCENDER-CONTROL-PLANE-OBJECTS-007/-008). Verify: the documented commands match the specs' `Command` fields exactly and no stale count or scope sentence remains.

## 6. Live-launch fix: drop the stop task

Design D2 (revised); spec `webui-podman-update` (T-WEBUI-PODMAN-UPDATE-001, -002). The first live launch of `update_webui_podman` failed at the playbook's first task: the real collection's `state: stopped` fails when the container does not exist and no `image` is given ("Cannot create container when image is not specified!"), so D2's not-found-idempotence assumption did not hold for `stopped`.

- [x] 6.1 Remove the "Stop running container if it exists" task from `update_webui_podman.yml` (design D2 revised: `state: absent` is idempotent on a missing container, and the collection's default `force_delete: true` makes it run `podman rm --force`, which stops and removes a running container). Verify: `ansible-playbook update_webui_podman.yml --syntax-check` passes and the playbook declares no `state: stopped` task.
- [x] 6.2 Update the `webui-update` scenario to the revised sequence: drop `stopped` from the stub `podman_container`'s `STATE_OPERATIONS` (the playbook no longer calls it) and update `verify.yml`'s expected journal operations from `stop, absent, absent, pull, start` to `absent, absent, pull, start` in all four cases (T-WEBUI-PODMAN-UPDATE-001..004), plus the stop-related comments in `converge.yml` and `verify.yml`. Verify: `molecule test -s webui-update` exits 0.
- [x] 6.3 Update `README.md`'s playbook description (it says the playbook "stops and removes the old container and image"). Verify: the documented sequence matches the playbook's tasks.
- [x] 6.4 Stage a byte-identical copy of `update_webui_podman.yml` into the scenario's state directory and have converge's four nested runs execute that copy (design D6: `ansible-playbook` prepends `<playbook_dir>/collections` ahead of `ANSIBLE_COLLECTIONS_PATH`, and the repo's gitignored `collections/` cache holding the real `containers.podman` was silently shadowing the stub, so the nested runs drove the real podman instead). Verify: `molecule test -s webui-update` exits 0 with all four cases' journals present and the present-case journal showing the stub's `absent, absent, pull, start` sequence.

## Workflow follow-up

- Gated live acceptance (touches the lab, not part of tracked tasks): re-run the entry point against the lab to create the template and re-sync the inventory with the corrected `webui` host, then launch `update_webui_podman` once against the real host to confirm the recreate sequence and the honest error path.
- The repo's pre-archive minor-version-bump convention (`AGENTS.md`: `uv version --bump minor`) cannot run — the repo has no Python manifest (`pyproject.toml`/`uv.lock`), so there is no version to bump for this user-visible change; record the manifest mismatch as a follow-up (same as the archived `integrate-molecule-testing` change).
- Archive the change after the project's review requirements are satisfied, then verify the archived result.
- After archive, refresh the `ascender-control-plane-objects` main spec's Purpose to include the `update_webui_podman` job template — the archive merge appends the new requirement but does not rewrite Purpose.
