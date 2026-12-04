# Proposal

## Why

The lab updates the open-webui container on the `webui` host by hand-running
`update_webui_podman.yml`; there is no Ascender job template for it, so the
update is invisible to the launch history and not repeatable from the
control plane. The playbook also declares play-level `ignore_errors: true`,
which makes every launch report success even when the pull or the container
start fails — the template can never signal a broken update.

## What Changes

- Add an `update_webui_podman` job template to `ascender_as_code.yml`:
  job type `run`, organization `20031`, project `rel_labs`, inventory
  `20031 Inventory`, playbook `update_webui_podman.yml`, single credential
  `ascender_machine_key`, `allow_simultaneous: false`,
  `ask_job_type_on_launch: true`. No survey, no credential/limit prompts —
  the playbook targets the dedicated single-host `webui` group and takes no
  variables.
- Add `update_webui_podman.yml` to the repository (it was hand-run outside
  version control) without play-level `ignore_errors: true` and without a
  separate stop task: the container/image remove tasks tolerate missing
  objects (the collection's default force delete also stops a running
  container), while pull and container-start failures fail the play so the
  job result is honest.
- Add the `webui` group to `inventory/hosts.yml` with the single host
  `beast.johnbuchanan.net` (the name the `rocky` and `vm_hosts` groups use)
  and the same `ansible_host` the `rocky` group gives that host; the repo
  file had no `webui` group at the base commit. The inventory source's
  content hash re-opens the SCM sync automatically, so no bootstrap change
  is needed.
- Extend `molecule/default/verify.yml` with the new template's stub-backed
  assertions, and add a `webui-update` Molecule scenario exercising the
  playbook's recreate sequence and honest-failure contract against
  scenario-local stubs.
- Update `README.md`'s template and playbook lists.

## Capabilities

### New Capabilities

- `webui-podman-update`: how `update_webui_podman.yml` recreates the
  `open-webui` container from the latest image on the `webui` group — the
  task sequence, the tolerated not-found cases, and which failures must
  fail the play.

### Modified Capabilities

- `ascender-control-plane-objects`: new requirement for the
  `update_webui_podman` job template and its stub-backed verification
  (fresh-run and idempotence scenarios).

## Impact

- `ascender_as_code.yml` — fourth job template task.
- `update_webui_podman.yml` — new to the repository; no play-level
  `ignore_errors` (launch failures now report as failures).
- `inventory/hosts.yml` — new `webui` group; content-hash triggers
  inventory source re-sync on next run.
- `molecule/default/verify.yml` — new assertion block; idempotence step now
  covers four templates.
- New `molecule/webui-update/` scenario.
- `README.md` — documentation lists.
