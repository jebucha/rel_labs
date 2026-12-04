# Design

## Context

See proposal.md — Why. Three job templates already exist in
`ascender_as_code.yml`, each mirrored by a stub-backed requirement in
`ascender-control-plane-objects` and assertions in
`molecule/default/verify.yml`. This change adds a single-host `webui`
group to `inventory/hosts.yml`; the inventory source's content hash
re-opens the SCM sync on any content edit, so the bootstrap chain needs no
change.

`update_webui_podman.yml` is new to the repository (it was hand-run on the
lab); as hand-run it declared play-level `ignore_errors: true`, which made
every launch report success.

## Goals / Non-Goals

**Goals:**

- Template contract identical in shape to `update_rust_server` so the
  verify block and idempotence story copy the established pattern.
- Launch outcomes become trustworthy: a failed update reports failed.
- Playbook behavior verifiable locally, with no podman and no target
  host, like `rust-update` verifies against a stubbed CLI.

**Non-Goals:**

- No survey, no limit/credential prompts, no multi-host fan-out.
- The commented-out Ollama refresh task stays commented; reviving it is
  a separate change.
- No change to `build_inventory.yml` or the visibility-wait machinery.

## Decisions

### D1. Template fields: exact twin of `update_rust_server`

`run`, org `20031`, project `rel_labs`, inventory `20031 Inventory`,
playbook `update_webui_podman.yml`, credential `ascender_machine_key`
only, `allow_simultaneous: false`, `ask_job_type_on_launch: true`, no
survey. The playbook targets the dedicated single-host `webui` group and
reads no extra vars, so `ask_limit_on_launch` (prometheus precedent) and
a survey (VM-template precedent) both have nothing to do. Alternatives
considered and rejected: limit prompt — meaningless with a one-host
group; survey for a "refresh Ollama too" toggle — no such task exists.

### D2. Error handling: drop `ignore_errors`, drop the stop task (revised after first live launch)

The original D2 removed the play-level `ignore_errors` on the
assumption that `containers.podman`'s `state: stopped`/`absent` and
`podman_image`'s `state: absent` are idempotent on not-present objects.
That assumption was wrong for `state: stopped`: in the real collection
(1.21.2, `podman_container_lib.py`'s `make_stopped`), a missing
container with no `image` parameter fails with "Cannot create container
when image is not specified!" — the playbook's first task ("Stop running
container if it exists") failed on the first live launch against the lab
host, which had no `open-webui` container. The webui-update stub modeled
the *assumed* semantics, so the scenario stayed green; the Risks note
below anticipated exactly this failure mode.

The fix removes the stop task outright rather than patching it:

- `state: absent` is genuinely idempotent on a missing container
  (`make_absent` reports no change), so the remove task needs no
  tolerance syntax.
- The collection's `force_delete` defaults to `true`, so the remove task
  runs `podman rm --force` — which already stops and removes a *running*
  container. The stop task was redundant in every case.

The sequence becomes: container remove → image remove → image pull →
container start. No `ignore_errors`, no `failed_when`; the honest-failure
scenarios in `specs/webui-podman-update/spec.md` still hold. The
webui-update stub drops the `stopped` state so it models only what the
playbook calls.

### D3. Local verification: scenario-local stub collection shadowing containers.podman

New Molecule scenario `molecule/webui-update/` with a stub
`containers.podman` collection (stub `podman_container` / `podman_image`
modules) placed first on `ANSIBLE_COLLECTIONS_PATH` so its FQCNs shadow
the real collection. The stubs journal each call (operation, arguments)
as JSON lines and read `WEBUI_STUB_FAIL_PULL` / `WEBUI_STUB_FAIL_START`
environment variables to inject failures on the pull and start
operations — mirroring how the stub-backed `default`/`exhaust` scenarios
use `MOLECULE_STUB_*` env vars. Converge exercises the success path with
the container and image present, then the missing-container/image
variant; the failure contracts follow `exhaust`'s expectation-of-failure
pattern. Verify reads the journal for T-001..T-004.

Alternative considered and rejected: stubbing the `podman` CLI on PATH
(the `rust-update` analogy). The real modules parse rich `podman inspect`
/`ps` JSON, so a CLI stub would have to fake far more than it saves;
shadowing two modules is smaller and deterministic.

### D4. Inventory fix

Add the `webui` group with the single host `beast.johnbuchanan.net` and
`ansible_host: 192.168.1.239`, matching the `rocky` group's entry for the
same host (the repo file had no `webui` group at the base commit; `.net`
is the name the `rocky` and `vm_hosts` groups use). The `source_vars` hash
in `build_inventory.yml` detects the content change and re-triggers the
source update on the next entry-point run; nothing else changes.

### D5. Pull-task parameter fix: `source: pull` → `state: present`

The playbook's pull task passes `source: pull` to
`containers.podman.podman_image`, which is not a parameter of that module —
the real collection (verified against 1.17.0) rejects the invocation with
"Unsupported parameters". The play-level `ignore_errors` (removed per D2)
has been masking this: the pull task failed on every run, so the new
container started from the stale local image and the app never updated.

Replace `source: pull` with `state: present`. `state: present` pulls only
when no matching image is cached locally — it will not re-pull over an
existing image — and the playbook's preceding "Remove current image" task
(`state: absent`) guarantees the image is absent by the time the pull runs,
so every launch pulls the fresh `latest` image. That remove-before-pull
ordering is the mechanism that keeps the update honest and must stay ahead
of the pull; no `force` is needed because the removal already forces the
pull. (The spec pins behavior — "pull the latest image" — not module
parameters, so the spec text is unchanged.) The webui-update stub journals a
`podman_image` `state: present` call as the `pull` operation.

### D6. Staged playbook copy for the nested runs (found while verifying the D2 fix)

`ansible-playbook` prepends "collections adjacent to the playbook" —
`<playbook_dir>/collections` — to the collection search order, ahead of
`ANSIBLE_COLLECTIONS_PATH`, first path winning namespace/name conflicts
(`ansible/cli/playbook.py` sets `AnsibleCollectionConfig.playbook_paths`;
`_collection_finder.set_playbook_paths` appends `/collections`). Run in
place, the repo playbook's adjacent directory is the repo root, whose
gitignored `collections/` cache — installed from `collections/requirements.yml`
— contains the real `containers.podman` 1.21.2. It silently beat the
scenario's stub: the nested runs drove the real podman instead of the stubs,
no journal was written, and the present-case capture failed with "journal
not found" — while each such run actually deleted and recreated the
open-webui container on whatever workstation ran the tests. The defect was
latent from the day the change landed: the scenario passed only while the
workstation's `collections/` cache did not yet contain `containers.podman`;
installing it per the requirements file re-armed the conflict. (Ad-hoc
`ansible -m` probes are unaffected — they have no playbook basedir — which
is what made the shadow miss so confusing to pin down.)

The fix: converge stages a byte-identical copy of the playbook into the
scenario's gitignored `.molecule` state directory, and the nested runs
execute that copy. The copy's adjacent directory holds no `collections/`,
so the stub — first on `ANSIBLE_COLLECTIONS_PATH` — resolves
deterministically regardless of the repo's collection-cache state. The copy
is re-staged from the repo file on every converge, so it can never go
stale; the "runs the real playbook" property holds at the byte level. The
lab's invocation path (AWX running the repo file directly) is unaffected —
there the adjacent rule finding the real collection is the intended
behavior.

## Risks / Trade-offs

- The first live launch falsified the original not-found-idempotence
  assumption for `state: stopped` (see D2's revision); the fix removed the
  stop task instead of adding a `failed_when`. The remaining assumption —
  that `state: absent` and `podman_image` report idempotent success for
  not-present containers/images — matches `containers.podman` 1.21.2's
  source (`make_absent` reports no change; image `absent` no-ops) and is
  modelled by the webui-update stub (T-002). Because the stub shadows the
  real collection, a future collection change would surface only at a live
  launch, not in the scenario; a targeted `failed_when` is then the fix.
- Stub shadowing cannot rely on collection-path ordering alone —
  ansible-playbook prepends `<playbook_dir>/collections` ahead of
  `ANSIBLE_COLLECTIONS_PATH` (design D6) — so the scenario stages the
  playbook and verify asserts the journal exists; a shadow miss surfaces as
  an obvious journal-missing failure rather than a silent pass.
- The playbook now failing on pull/start errors is a behavior change for
  anyone scripted around its always-green result → the lab has no such
  automation yet; first live launch confirms on the real host.

## Migration Plan

1. Land the change; run `molecule test -s default` and
   `molecule test -s webui-update`.
2. Re-run the entry point against the lab (live gate as usual) to create
   the template and re-sync the inventory with the corrected host.
3. Launch `update_webui_podman` once against the real webui host to
   confirm the sequence and the honest error path.

Rollback: delete the template task and restore the playbook; the
inventory entry is harmless to keep.

## Test Strategy

- **Runner:** Molecule 26.11.0 on ansible-core 2.19.11, installed per
  `README.md` → Development (`uv tool install --python 3.13
  "molecule==26.11.0" --with "ansible-core==2.19.11"`); the ad-hoc module
  probe in task 2.2 also needs `ansible` on `PATH`.
- **Full-suite command:** `molecule test -s default && molecule test -s exhaust && molecule test -s vm-contract && molecule test -s rust-update && molecule test -s webui-update`
- **Prerequisites:**
  - `cmd: molecule --version`
  - `cmd: ansible-playbook --version`
- regression: enabled
- suite-timeout: 900

The `live` and `vm-live` scenarios are excluded: both are destructive and
gated on lab credentials (see `AGENTS.md`). The full-suite command is the
same five-scenario local run task 4.1 verifies.
