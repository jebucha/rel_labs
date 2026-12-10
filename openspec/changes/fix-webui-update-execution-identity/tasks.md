# Tasks

## 1. Stub collection extensions (webui-update)

- [ ] 1.1 Extend the `podman_image` stub so the pull operation returns the
  real module's result shape — `image: [{Id: <STUB_IMAGE_ID>, RepoTags:
  [name], ...}]`, a list of image inspect dicts — with the fixed fake digest
  `STUB_IMAGE_ID` defined as a module-level constant (design D3.1); verify
  with `python3 -m py_compile` on the stub and `molecule test -s
  webui-update` still green (additive change, existing assertions
  unaffected).
- [ ] 1.2 Add the `podman_container_info` stub to the scenario's stub
  collection: argument spec `name` (list of str, mirroring the real 1.21.2
  module), journals operation `info` before acting, returns `changed: false`
  and one container (`State.Running: true`, `Image: STUB_IMAGE_ID`, `Name:
  open-webui`) by default, and `State.Running: false` when
  `WEBUI_STUB_FAIL_VERIFY=1` (design D3.2); verify by invoking the stub
  module directly (`echo '{"ANSIBLE_MODULE_ARGS": {"name":
  ["open-webui"]}}' | python3 <stub>.py` with `WEBUI_STUB_JOURNAL` set —
  both default and `WEBUI_STUB_FAIL_VERIFY=1` outputs carry the expected
  `containers` content and journal line).

## 2. Playbook verification task and scenario contracts

- [ ] 2.1 Add the post-run verification to `update_webui_podman.yml`:
  `register` the pull task's result, then a `containers.podman.podman_container_info`
  task (`name: open-webui`) plus an assert that exactly one container is
  returned, `State.Running` is true, and its `Image` equals the pulled
  image's `Id` (length checked before indexing); the `fail_msg` names the
  identity trap — the container may be missing because the job connected to
  the wrong user's podman store (design D1); verify with
  `ansible-playbook --syntax-check update_webui_podman.yml`.
- [ ] 2.2 Extend `molecule/webui-update/converge.yml`: a fifth case
  `fail-verify` running the staged playbook with `WEBUI_STUB_FAIL_VERIFY=1`
  in a block/rescue capture (fail-pull/fail-start pattern), capturing rc,
  the control env var, stdout/stderr, and the journal; add the case's files
  to the stale-capture cleanup list (design D3.3); verify with
  `molecule test -s webui-update` reaching the new case's capture step.
- [ ] 2.3 Extend `molecule/webui-update/verify.yml`: update the T-001 and
  T-002 journal sequence assertions to the five-operation sequence
  (`['podman_container', 'podman_image', 'podman_image', 'podman_container',
  'podman_container_info']` / `['absent', 'absent', 'pull', 'start',
  'info']`); add T-WEBUI-PODMAN-UPDATE-005 (steady-state case: `info` is the
  journal's last operation and its args name `open-webui`) and
  T-WEBUI-PODMAN-UPDATE-006 (fail-verify case: rc != 0, the run reached the
  verification task, reported the injected not-running state, and `info` is
  the last journaled operation); verify with `molecule test -s webui-update`
  exiting 0 with the new assertions in place.

## 3. Integration checks

- [ ] 3.1 Run the full local suite — `molecule test -s default && molecule
  test -s exhaust && molecule test -s vm-contract && molecule test -s
  rust-update && molecule test -s webui-update` — all five green; `default`
  carries the already-landed -007 `extra_vars` pin assertion, confirming the
  control-plane delta matches the implementation.
- [ ] 3.2 Live confirmation (lab-gated, per AGENTS.md): re-run the entry
  point `ascender_as_code.yml` against the lab — the `update_webui_podman`
  template task reports no change (the live JT already carries the pin in
  canonical form); force `POST /api/v2/projects/23/update/`, confirm
  `scm_revision` matches the release HEAD, launch `update_webui_podman`
  once, and confirm the job succeeds with the verification task passing:
  root store, container running, image match, `/health` green.

## Workflow follow-up

- Validate with a fresh-session model via `opsx-validate` (AGENTS.md
  workflow), then archive with `opsx-archive`.
- Before archiving, bump the app's minor version: `uv version --bump minor`
  (never hand-edit `pyproject.toml`) — the change ships user-visible
  behavior (the webui update job now updates the served container and fails
  loudly when it cannot).
