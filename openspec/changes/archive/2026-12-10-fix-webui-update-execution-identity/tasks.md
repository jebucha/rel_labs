# Tasks

## 1. Stub collection extensions (webui-update)

- [x] 1.1 Extend the `podman_image` stub so the pull operation returns the
  real module's result shape — `image: [{Id: <STUB_IMAGE_ID>, RepoTags:
  [name], ...}]`, a list of image inspect dicts — with the fixed fake digest
  `STUB_IMAGE_ID` defined as a module-level constant literal in this stub
  file (the same literal is defined in the info stub, task 1.2; the stubs
  are standalone entrypoints, so the pair is kept in sync by review —
  design D3.1); verify with `uv run python -m py_compile
  molecule/webui-update/collections/ansible_collections/containers/podman/plugins/modules/podman_image.py`
  and `molecule test -s webui-update` still green (additive change,
  existing assertions unaffected).
- [x] 1.2 Add the `podman_container_info` stub at
  `molecule/webui-update/collections/ansible_collections/containers/podman/plugins/modules/podman_container_info.py`
  to the scenario's stub collection: argument spec `name` (list of str,
  mirroring the real 1.21.2 module), journals operation `info` before
  acting, returns `changed: false` and one container (`State.Running:
  true`, `Image: STUB_IMAGE_ID` — the same constant literal as task 1.1,
  `Name: open-webui`) by default; `WEBUI_STUB_FAIL_VERIFY=1` reports
  `State.Running: false`, `WEBUI_STUB_FAIL_VERIFY=missing` returns
  `containers: []`, and `WEBUI_STUB_FAIL_VERIFY=stale` reports a running
  container whose `Image` differs from `STUB_IMAGE_ID` (design D3.2);
  verify by invoking the stub module directly (`echo
  '{"ANSIBLE_MODULE_ARGS": {"name": ["open-webui"]}}' | uv run --python
  3.13 --with ansible-core==2.19.11 python
  molecule/webui-update/collections/ansible_collections/containers/podman/plugins/modules/podman_container_info.py`
  with `WEBUI_STUB_JOURNAL` set — the bare `uv run` environment resolves
  Python 3.15, which ansible-core 2.19.11 cannot run under, so the flags
  pin the interpreter and the same ansible-core the repo uses — the
  default and all three `WEBUI_STUB_FAIL_VERIFY` mode outputs carry the
  expected `containers` content and journal line).

## 2. Playbook verification task and scenario contracts

- [x] 2.1 Add the post-run verification to `update_webui_podman.yml`:
  `register` the pull task's result, then a `containers.podman.podman_container_info`
  task (`name: open-webui`) plus two asserts: (1) exactly one container is
  returned (`containers | length == 1`, checked before any indexing) with
  a `fail_msg` carrying the literal prefix `post-run verification failed`
  and naming the identity trap — the container may be missing because the
  job connected to the wrong user's podman store; (2) that container's
  `State.Running` is true and its `Image` equals the pulled image's `Id`
  — the pulled `Id` read from the registered pull result's `image` list,
  whose length the assert checks to be exactly one before indexing, so a
  future shape change fails this loud assert instead of an indexing error
  (the design D1 Risks guard) — with a `fail_msg` carrying the same
  literal prefix and rendering the observed `State.Running`, `Image`, and
  pulled `Id` values (design D1);
  verify with `ansible-playbook --syntax-check update_webui_podman.yml`.
- [x] 2.2 Extend `molecule/webui-update/converge.yml`: a fifth case
  `fail-verify` running the staged playbook with `WEBUI_STUB_FAIL_VERIFY=1`
  in a block/rescue capture (fail-pull/fail-start pattern), capturing rc,
  the control env var, stdout/stderr, and the journal; add `fail-verify-missing`
  (`WEBUI_STUB_FAIL_VERIFY=missing`) and `fail-verify-stale`
  (`WEBUI_STUB_FAIL_VERIFY=stale`) cases the same way, and add all three
  cases' files to the stale-capture cleanup list (design D3.3); refresh
  the scenario's now-stale source comments: converge.yml's "Four cases"
  header to the full case list, molecule.yml's scenario summary line
  (T-001 through -008), and webui_inventory.yml's note that "the play's
  `become: yes` would prompt" (the play no longer carries `become`; the
  nested runs pass `ansible_become=false` so the stubs need no root);
  verify with `molecule test -s webui-update` reaching the new cases'
  capture steps.
- [x] 2.3 Extend `molecule/webui-update/verify.yml`: update the T-001 and
  T-002 journal sequence assertions to the five-operation sequence
  (`['podman_container', 'podman_image', 'podman_image', 'podman_container',
  'podman_container_info']` / `['absent', 'absent', 'pull', 'start',
  'info']`); add T-WEBUI-PODMAN-UPDATE-005 (steady-state case: `info` is the
  journal's last operation and its journaled args name is the list
  `['open-webui']` — the real module's `name` argument is a list — the
  naming assertion lives here only, not in T-001), T-WEBUI-PODMAN-UPDATE-006
  (fail-verify case: rc != 0, the run reached the verification task, the
  output contains `post-run verification failed` with rendered
  `State.Running=False`, and `info` is the last journaled operation),
  T-WEBUI-PODMAN-UPDATE-007 (fail-verify-missing case: rc != 0, output
  contains `post-run verification failed` and `wrong user's podman store`,
  `info` last), and T-WEBUI-PODMAN-UPDATE-008 (fail-verify-stale case:
  rc != 0, output contains `post-run verification failed` with the rendered
  differing `Image`/`Id` values, `info` last); refresh verify.yml's header
  comment and its Test-Requirement-ID inventory to T-001 through -008;
  verify with `molecule test -s webui-update` exiting 0 with the new
  assertions in place.

## 3. Integration checks

- [x] 3.1 Run the full local suite — `molecule test -s default && molecule
  test -s exhaust && molecule test -s vm-contract && molecule test -s
  rust-update && molecule test -s webui-update` — all five green; `default`
  carries the already-landed -007 `extra_vars` pin assertion and the -008
  idempotence re-run covering the pinned template task, confirming the
  control-plane delta matches the implementation (that
  delta is landed work formalized by this change's spec — it has no
  implementation task here, only this confirmation and task 3.2's live
  re-run).
- [x] 3.2 Live confirmation (lab-gated, per AGENTS.md; the live
  counterpart of design.md's Migration Plan step 2 — it carries no spec
  scenario of its own, the same behavior being pinned offline by
  T-WEBUI-PODMAN-UPDATE-001 through -008): re-run the entry
  point `ascender_as_code.yml` against the lab — the `update_webui_podman`
  template task reports no change (the live JT already carries the pin in
  canonical form); force `POST /api/v2/projects/23/update/`, confirm
  `scm_revision` matches the release HEAD, launch `update_webui_podman`
  once, and confirm the job succeeds with the verification task passing:
  root store, container running, image match, `/health` green. Live
  confirmation recorded 2026-12-10: job 346 (validation VD-3 follow-up).

## Workflow follow-up

- Validate with a fresh-session model via `opsx-validate` (AGENTS.md
  workflow), then archive with `opsx-archive`. No version bump applies:
  AGENTS.md's `uv version --bump minor` rule targets the Python-app
  stack, and this repo carries no `pyproject.toml` or other versioned
  app artifact (verified 2026-12-10) — the rule's premise does not hold
  here.
