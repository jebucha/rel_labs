# Design

## Context

See proposal.md — Why. The identity half of this change is already landed
and verified live (commits `4c42188`, `8681eda`, `70c42f8`; live job 336
ran as uid 0, updated the root-store container to v0.14.0, health green).
What remains: the post-run verification task, its scenario contracts, and
the corrected design history. The constraints that shaped the approach:

- **Two podman stores, one served container.** Users hit the root-store
  container (real 1.2G data volume, owns :8080). The machine credential
  (`ascender_machine_key`, `inputs.username=john`) connects as john, whose
  rootless store got a shadow container crash-looping on
  `[Errno 98] address already in use` from Dec 4 onward.
- **The webui-update scenario runs the real playbook** (staged byte-identical
  copy, design D6 of the archived change) nested against a scenario-local
  stub `containers.podman` collection; the `webui` group resolves to a local
  host, `ansible_become=false`. Anything the verification task adds must be
  modelable by that stub — builtins like `ansible.builtin.uri` cannot be
  shadowed by a collection and would hit the test machine's localhost.
- **Launch does not reliably sync the project first.** Job 330 raced a push
  and ran a stale rev; the reliable sequence is
  `POST /api/v2/projects/23/update/` → confirm `scm_revision` → launch
  (syncs take ~2 min; the GitHub SSH fetch is slow/flaky).

## Platform facts (verified, do not re-derive)

Established 2026-12-10 on the lab Ascender (v25.6.3 EE, ansible-core
2.16.19) and recorded so future work does not re-derive them:

1. **Jobs SSH as the machine credential's username** (`inputs.username`,
   here `john`), not as any user named in the playbook — unless the override
   lands (fact 4).
2. **The play's `become` keyword is ignored.** Three independent proofs:
   webui job facts showed `effective_uid=1000` with john's store modified
   and root's untouched; prometheus job 276 (`become: true`) failed with
   "This command has to be run under the root user"; job 326 ran john's
   tasks regardless.
3. **`become_enabled=true` on the template is ineffective.** Test job 326
   (flag PATCHed on, then reverted to `False`) still ran as uid 1000.
4. **`vars: ansible_user` overrides the credential's user only when the play
   does NOT request `become`.** Jobs 292 (rust → `rustserver`) and 336
   (webui → `root`) had no `become` and connected as the overridden user;
   job 332 (`become: yes` + `vars: ansible_user: root`) connected as john.
   The mechanism is unproven — treat as empirical: never combine `become`
   with an `ansible_user` override on this platform.
5. **Play vars are the right place for host identity overrides** — no
   inventory-level `ansible_user` exists anywhere (inventory 10's host
   variables carry only `ansible_host`), and the rust precedent shows play
   vars suffice without `become`.

## Corrected design history

The archived change `2026-12-04-add-webui-podman-update` recorded the wrong
mechanism for the symptom it fixed. The archive is left untouched (a frozen
historical record); the corrections, for anyone reading that design:

- **D5's rationale was wrong.** It claimed the pull task failed on every
  run (masked by `ignore_errors`) so the container "started from the stale
  local image". The pull never failed. Every Ascender launch since Dec 4
  ran as john and rebuilt the shadow in john's store — the root-store
  container users hit was never touched by any job. There is no Ascender job
  older than Dec 4 for `update_webui_podman` at all.
- **"The old form worked" was manual runs.** The root container was created
  by hand on Nov 25; the playbook never reached it via Ascender. The
  playbook's recreate logic was exonerated entirely — job 325/326 event
  streams show it doing exactly what it says, in the wrong store.
- **D2's "the lab host had no `open-webui` container"** was store-relative:
  root's store had one; john's did not. D2's fix (drop the stop task, rely
  on `state: absent` + force delete) remains correct.
- **D6's note** that "AWX running the repo file directly" is the lab's path:
  the actual runner is the Ascender execution environment
  (`/runner/project/…`, ansible-core 2.16.19, repo `ansible.cfg` loaded).
  The staged-copy logic is unaffected.

## Goals / Non-Goals

**Goals:**

- A job that leaves the served container missing, stopped, crash-looping, or
  on a stale image reports **failed**, never successful.
- The verification is deterministic under the webui-update stub scenario
  (no real podman, no network, no port dependencies).
- The corrected history and platform facts are recorded where future work
  will find them (this design + the playbook's identity comment).

**Non-Goals:**

- No HTTP health-check task in the playbook (D1 rationale; live evidence
  below covers the serving path once).
- No standardization on rootless podman — rejected earlier: it would move
  the user's 1.2G data volume for no functional gain.
- No cleanup automation for the shadow: it is removed on the live host
  (Dec 10) and the identity fix prevents recurrence; a watcher is
  over-engineering for a one-host lab.
- No change to `build_inventory.yml`, credentials, or other templates. The
  commented-out Ollama task stays commented.

## Decisions

### D1. Verification: podman state + image identity, not HTTP

After the start, the playbook registers the pull result, queries the running
container with `containers.podman.podman_container_info` (`name:
open-webui`), and asserts in two steps: (1) exactly one container
returned, `containers | length == 1`, whose `fail_msg` carries the literal
prefix `post-run verification failed` and names the identity trap (the job
may have connected to the wrong user's podman store); (2) that container's
`State.Running` is true and its `Image` — the image ID, distinct from the
separate `ImageDigest` field — equals the pulled image's `Id`, whose
`fail_msg` carries the same literal prefix and renders the observed
`State.Running`, `Image`, and pulled `Id` values. A real
`podman_container_info` with a not-present name returns `containers: []`
(verified against the vendored 1.21.2 source: `get_containers_facts`
returns `[]` on "no such"), so a wrong-store connection — the incident's
failure mode — fails assertion (1).

The assertion covers every failure mode the incident produced:

| Failure mode (Dec 4–10) | Caught by |
|---|---|
| Job connected to the wrong store | `containers` empty → length assertion |
| Shadow crash-looping on port conflict | `State.Running` false |
| Container running a stale image | `Image` ≠ pulled `Id` |
| Start failure | already fails at the start task (T-004) |

**HTTP health check considered and rejected for the playbook.** It would hit
whatever answers on the test machine's :8080 during the nested scenario run
(nondeterministic; `ansible.builtin.uri` cannot be shadowed by the stub
collection), and the podman check already covers the observed failure
classes. The serving path end-to-end was proven once, live: job 336 →
`/health` `{"status":true}` on the new container's uvicorn → the user's
browser (192.168.1.191) served the new frontend chunks. Residual risk
(container up, healthy, serving a wrong volume) is covered by the pinned
volume in the start task and recorded under Risks.

### D2. Identity pin stays doubled: play vars + template `extra_vars`

Job 336 verified both levers together. Fact 4 (play vars win without
`become`) proves the play-level pin is sufficient on its own — the rust
precedent (job 292) had no template `extra_vars`. The template-level pin is
kept as defense in depth: it is codified as code (`ascender_as_code.yml`),
visible to anyone auditing the template, and immune to a future playbook
edit dropping the play var. Cost is one field. The live JT 42 was aligned
to the module's canonical form (`'{"ansible_user": "root"}'`) so a re-run of
the entry point reports no change.

### D3. Stub extensions for the verification contract

Three additions to `molecule/webui-update/`, all following the existing stub
patterns (journal-before-acting, control env vars, loud refusal without
`WEBUI_STUB_JOURNAL`):

1. **`podman_image` stub**: the pull operation additionally returns
   `image: [{Id: <STUB_IMAGE_ID>, ...}]`, mirroring the real module's
   pull result shape (a list of image inspect dicts) — job 332's stdout
   confirmed the real shape. The fixed fake digest `STUB_IMAGE_ID` is a
   module-level constant literal defined in each stub file (the stubs are
   standalone entrypoints, so the literal is duplicated between the image
   and info stubs and kept in sync by review).
2. **New `podman_container_info` stub**: journals operation `info` with the
   target name; by default returns one container — `State.Running: true`,
   `Image` equal to `STUB_IMAGE_ID`, `Name: open-webui`. The
   control env var `WEBUI_STUB_FAIL_VERIFY` selects the injected
   verification-failure state: `1` reports `Running: false` (the
   crash-looped shadow state, T-006), `missing` returns `containers: []`
   (the wrong-store state, T-007), and `stale` reports `Running: true` with
   an `Image` ID different from `STUB_IMAGE_ID` (T-008) — each of which the
   playbook's assertions must fail on.
3. **Converge**: a fifth case, `fail-verify`, following the fail-pull /
   fail-start block-rescue capture pattern, plus `fail-verify-missing` and
   `fail-verify-stale` cases injecting the other two knob modes the same
   way; the present/missing captures'
   journals grow the trailing `info` operation, and verify's T-001/T-002
   sequence assertions become five operations
   (`['podman_container', 'podman_image', 'podman_image', 'podman_container',
   'podman_container_info']` / `['absent', 'absent', 'pull', 'start',
   'info']`). T-003/T-004 are unchanged: a play failing at pull/start never
   reaches the verification.

The verify step additionally asserts each fail-verify run reached the
verification task, its output carried the literal `post-run verification
failed` prefix with the injected state (rendered `State.Running=False` for
-006, `wrong user's podman store` for -007, the differing `Image`/`Id`
values for -008), and journaled `info` as the last operation.

### D4. Archive untouched; corrections live here

Editing an archived change's design.md would rewrite history that validation
reports and audits reference. This design's "Corrected design history"
section is the single correction point, and the playbook's identity comment
(landed in `70c42f8`) carries the operative warning ("do not re-add
`become`") where a future editor will actually read it.

## Risks / Trade-offs

- **`become`/`ansible_user` interaction is empirical, not explained** → the
  double pin (D2) plus the verification task (D1) make any future
  precedence change surface as a loud job failure naming the identity trap,
  not a silent wrong-store update.
- **The pull-result shape assumption** (`image` a non-empty list after
  `state: present`, following a guaranteed `state: absent`) → the playbook
  asserts the list length before indexing, and the remove-before-pull
  ordering (archived D5, still sound as ordering) guarantees a pull ran. If
  a future collection changes the shape, the assert fails loudly.
- **Verification cannot catch "up and healthy on the wrong volume"** → the
  start task pins the named volume; the volume is the root store's real data
  volume; a wrong-volume outcome would require the identity fix to regress
  AND the volume name to change. Accepted residual.
- **The `info` call adds one module invocation per run** → negligible on a
  monthly-updated host; the scenario journals it deterministically.

## Migration Plan

1. Implement the verification task and stub/scenario extensions; run the
   full local suite:
   `molecule test -s default && molecule test -s exhaust && molecule test -s vm-contract && molecule test -s rust-update && molecule test -s webui-update`.
2. Re-run the entry point (`ascender_as_code.yml`) against the lab —
   idempotent by design (the live JT already carries the pin); then force
   `POST /api/v2/projects/23/update/`, confirm `scm_revision` matches HEAD,
   and launch `update_webui_podman` once (Context's launch-sequence bullet) to
   confirm the verification task passes against the real host: root store,
   container running, image match.

No version bump applies before archiving: AGENTS.md's `uv version --bump
minor` rule targets the Python-app stack, and this repo carries no
`pyproject.toml` or other versioned app artifact (verified 2026-12-10) —
the rule's premise does not hold here.

Rollback: revert the verification task commit; the identity fix stands
alone. Removing the pin would recreate the incident — it is not a rollback
candidate.

## Test Strategy

- **Runner:** Molecule 26.11.0 on ansible-core 2.19.11, installed per
  `README.md` → Development; test commands via `uv run` where they are
  pytest commands (none here — the suite is Molecule).
- **Full-suite command:** `molecule test -s default && molecule test -s exhaust && molecule test -s vm-contract && molecule test -s rust-update && molecule test -s webui-update`
- **Prerequisites:**
  - `cmd: molecule --version`
  - `cmd: ansible-playbook --version`
- regression: enabled
- suite-timeout: 900

The `live` and `vm-live` scenarios are excluded (destructive, lab-gated per
`AGENTS.md`); the live confirmation is migration step 2's single gated
launch, not a scenario.
