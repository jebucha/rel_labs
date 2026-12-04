# Design

## Context

See proposal.md — Why. Three job templates already exist in
`ascender_as_code.yml`, each mirrored by a stub-backed requirement in
`ascender-control-plane-objects` and assertions in
`molecule/default/verify.yml`. The `webui` inventory group (one host)
already exists in `inventory/hosts.yml`; the inventory source's
content hash re-opens the SCM sync on any content edit, so the bootstrap
chain needs no change.

The playbook currently declares play-level `ignore_errors: true`, which
predates this change and makes every launch report success.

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

### D2. Error handling: drop `ignore_errors` outright, no `failed_when`

`containers.podman`'s `podman_container` with `state: stopped`/`absent`
and `podman_image` with `state: absent` are idempotent on
not-present objects: they report success without change, they do not
error. So the blanket `ignore_errors` (and any per-task `failed_when`
band-aid) can simply be removed; the honest-failure scenarios in
`specs/webui-podman-update/spec.md` then hold with no extra syntax. The
webui-update stub models exactly this not-found semantics.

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

Rename `beast.johnbuchanan.ne` to `beast.johnbuchanan.net` and give the
entry `ansible_host: 192.168.1.239`, matching the `rocky` group's entry
for the same host. The `source_vars` hash in `build_inventory.yml`
detects the content change and re-triggers the source update on the next
entry-point run; nothing else changes.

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

## Risks / Trade-offs

- The no-`failed_when` decision assumes the collection keeps reporting
  idempotent success for not-present containers/images → the
  webui-update stub pins that contract (T-002); if a future collection
  version errors instead, the scenario fails loudly and a targeted
  `failed_when` is the fix.
- Stub shadowing depends on collection-path ordering → the scenario sets
  the path explicitly and verify asserts the journal exists, so a shadow
  miss surfaces as an obvious journal-missing failure rather than a
  silent pass.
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
inventory typo fix is harmless to keep.
