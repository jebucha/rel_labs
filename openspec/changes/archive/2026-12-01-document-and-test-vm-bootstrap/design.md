# Design

## Context

See proposal.md for motivation. The constraints that shape the approach:

- `molecule/stub_ascender.py` is a deliberately minimal double: generic
  collection tables (POST create echoing the body verbatim, filtered GET
  list, GET detail, PATCH) plus a few special routes. The
  `ctrliq.ascender` modules are written against that shape — records carry
  `type`/`url`, updates read `existing_item['type']`, and `related.*` URLs
  are handed to `build_url()` as relative paths.
- Module behavior verified against the vendored collection
  (`collections/ansible_collections/ctrliq/ascender/`):
  - `credential_type` uses the standard `get_one` /
    `create_or_update_if_needed` path against `/api/v2/credential_types/` —
    the generic collection mechanism is sufficient.
  - `job_template` resolves each `credentials` name via
    `resolve_name_to_id('credentials', …)` → `GET /api/v2/credentials/?name=…`;
    a 404 there fails the module. The stub has no `credentials` view — this
    never bit because at the archived scenario the template's `credentials`
    list was empty; it is non-empty now.
  - `job_template` compares `survey_spec` by **GETting** the stored spec from
    `existing_item.related.survey_spec` on every run and **POSTing** the new
    spec to that same relative URL only when it differs. The stub must
    therefore serve the survey spec on a GET/POST pair and echo the POSTed
    body verbatim (the module compares the returned JSON against its own
    dict; verbatim storage makes the re-run report no change).
- Every `libvirt_vm` role validation task precedes the first libvirt call
  (`List existing libvirt domains`), so invalid-input runs fail on any
  Ansible target with no libvirt installed. The dev box has KVM but no
  libvirt; the Rocky template and bridges live on the lab VM host
  (`beast.johnbuchanan.net`, the `vm_hosts` group).
- The user has already created a real VM on `beast` through the Ascender
  survey path, so the lab preconditions (template, bridge, guest agent in
  the template, key injection) are known-good.
- The repo's established patterns to reuse: the `exhaust` scenario's
  captured-failure state file; the `live` scenario's allowlist +
  credentials gating in `prepare`; the `default` scenario's single
  verify play asserting against the API.

## Goals / Non-Goals

**Goals:**

- `molecule test -s default` green again, with verify asserting the full
  new control-plane contract (credential type, both job templates, survey).
- Executable contracts for the role's validation failures with zero
  hardware dependency (local, fast, no libvirt).
- A gated lab scenario covering the role's create/IP/autostart/destroy
  paths plus the already-exists, orphaned-overlay, and IP-timeout failures,
  whose failure modes cannot strand a VM on the lab host.
- README/AGENTS describing the repo as it is, including the test matrix.

**Non-Goals:**

- No changes to the `libvirt_vm` role's behavior beyond the already-made
  autostart baseline fix (no new knobs, no check-mode work, no
  `meta/argument_specs.yml`).
- No stubbing/faking of libvirt itself — the positive paths are only
  exercised against real libvirt, in the gated scenario.
- No changes to the vendored `prometheus` / `node_exporter` /
  `blackbox_exporter` roles or their upstream molecule tests.
- No changes to the `ascender-inventory-bootstrap` spec or its scenarios.

## Decisions

**D1 — Stub: extend the generic mechanism, plus one static collection and
one related-endpoint pair.**
Add `credential_types` to the stub's `TYPES` / `DEFAULT_FIELDS` /
collections dicts and the POST/GET/PATCH route regexes (it behaves exactly
like `job_templates`). Add a **static** `credentials` list view — three
records named `ascender_machine_key`, `ascender_api`, `ascender_2026_keypair`
through the existing `_filtered_static` pattern, like `organizations` and
`projects` — because the module only name-resolves against it, never
creates. Add `related: {survey_spec: "/api/v2/job_templates/<id>/survey_spec/"}`
to every `job_templates` record (create path), plus a GET route returning
the stored spec (404 if never POSTed, matching the real API's not-found)
and a POST route storing the body verbatim on the record **and answering
200** — the module treats any other status as a failed survey update, so
the route cannot reuse the stub's 201 create helper unchanged.
*Alternatives:* a special-cased credential handler (rejected — breaks the
stub's uniform "body echoed verbatim" invariant the module update paths
rely on); asserting survey content from the create body only (rejected —
the module's re-run comparison GETs the related endpoint, so a stub
without it reports changed on the idempotence step).

**D2 — Default-scenario verify: extend, don't fork.**
Keep the one verify play; add fetch tasks for the credential type and the
`create_rocky10_vm` template and fold the new assertions into the existing
assert task (the file's header comment already maps Test Requirement IDs to
this file; extend that mapping, and extend the scenario ID map in
`molecule/default/molecule.yml` too — its comment currently names only the
inventory-bootstrap IDs and says "the idempotence step is -007", while the
new -002 rides the same step). The survey is asserted structurally: for
each of the six questions, by `variable`, check `type`, `required`,
`default`, `min`/`max` where present, and `choices` where present — and
assert the integer minimums are ≥ the role's validation lower bounds
(memory 1024, vcpus 1, disk 20). This encodes "the survey cannot ask for
values the role would reject".
*Alternative:* a second verify play (rejected — one set of assertions per
scenario file is the established shape, and the fetches share the org/inventory
lookups).

**D3 — `vm-contract` scenario: explicit per-case blocks, exhaust-style
capture.**
New stub-less, driver-default scenario under `molecule/vm-contract/`.
Its `molecule.yml` mirrors the existing scenarios' `ansible.cfg` block
(`collections_path: ../../collections`) and adds `roles_path: ../../roles`:
Molecule writes and exports its own `ansible.cfg`, so the repo's
`roles_path = ./roles` is not in effect, and playbook-adjacent lookup from
`molecule/vm-contract/` cannot see the repo's `roles/` tree.
Converge runs the role against `localhost` once per invalid input — six
explicit block/rescue blocks (not a loop: a loop failure would capture only
the first case) — each block failing into its own state file
(`.molecule/vm-contract/fail-<case>.yml` carrying the failed task name and
message, the exhaust pattern). Each case supplies minimal **valid sibling
inputs** so it trips exactly its target assert (e.g. the bridge case needs
a valid name, a valid user, and a `public_key`, or it would fail earlier).
Verify reads the six state files and asserts the exact message fragments
named in the spec. No prepare/cleanup: nothing is created.
*Alternatives:* parametrizing via `include_vars` in a loop (rejected —
capture granularity); testing these paths in `vm-live` (rejected — burns a
gated lab run for what localhost answers in seconds).

**D4 — `vm-live` scenario: gated like `live`, self-cleaning by
construction.**
New scenario under `molecule/vm-live/`, gated like
`molecule/live/prepare.yml`. Two exported key-pair variables supply the
material: `VM_LIVE_PUBKEY_FILE` (public key, base64-injected as
`public_key`) and `VM_LIVE_SSH_KEY` (private key, used only by the SSH-login
assert). Both files must exist; the private key is expected outside the
working tree (for example under `~/.ssh/`) and is documented in README
alongside the `.env` convention. `VM_LIVE_HOST` must name an allowlisted lab
host (initially `beast.johnbuchanan.net`).
Molecule passes its own `--inventory` to every playbook, so the repo's
`inventory/hosts.yml` is not consulted and `hosts: vm_hosts` would match
nothing. A shared `molecule/vm-live/gate.yml` play is therefore imported
first by `prepare`, `converge`, `verify`, and `cleanup`: it validates the env
vars (allowlist, both key files, private key outside the working tree) and
`add_host`s the target into the `vm_live_hosts` group with `ansible_user`
and `become` vars, so every later play targets that group. The scenario's
`molecule.yml` also mirrors the existing `ansible.cfg` block
(`collections_path: ../../collections`) and adds `roles_path: ../../roles`,
for the reason given in D3. Its test sequence is syntax, prepare, converge,
verify, cleanup — no create/destroy (the default driver manages nothing) and
no idempotence step (the already-exists case owns the second-run contract).
`prepare` then asserts the preconditions the user's manual run validated:
template image present, `bridge0` up, and no VM named `vm-live-a`,
`vm-live-b`, or `vm-live-orphan`.
Converge runs on the lab host with `become: true`, using the dedicated names
`vm-live-a`, `vm-live-b`, and `vm-live-orphan`:
- VM A: created with the state passed **capitalized** (`"Present"`) to
  exercise survey-style normalization; `public_key` supplied as base64 of
  `VM_LIVE_PUBKEY_FILE` (the role's default decoding).
- Live asserts (verify): A running, overlay disk present, user + key
  present, sshd password auth and root login disabled, SSH login with
  `VM_LIVE_SSH_KEY` succeeds, A's autostart enabled (default), reported IP
  reachable with an OpenSSH banner.
- VM B: created inside a captured block with `libvirt_vm_autostart: false`
  and a one-attempt IP budget (`libvirt_vm_ip_retries: 1`,
  `libvirt_vm_ip_delay: 1`), so the run fails at the IP wait while B exists.
  Verify asserts the captured message names the discovery source and the
  `1s` budget, and that B's autostart is disabled.
- Already-exists: converge re-runs the role against A inside a captured
  block and verify asserts the captured failure names the VM (the second
  run must fail, not re-create).
- Orphaned overlay: converge writes a plain file at `vm-live-orphan`'s disk
  path and runs the role against that name inside a captured block, removing
  the file immediately after capture; verify asserts the captured failure
  names the disk path and the VM, with no such domain defined.
- Destruction: `cleanup` runs `state: absent` for A, asserts the post-destroy
  contract (domain undefined, overlay gone, template size unchanged),
  re-runs absent for A (no-op success), then destroys B and removes any
  orphan overlay file.
- **Stranding guarantee:** the create/assert tasks run in a block whose
  `rescue` records the failure, destroys both VMs and removes the orphan file
  (errors ignored), followed by a re-fail with the recorded message — so an
  assertion failure in verify's path still cleans up; `cleanup` is a second,
  idempotent safety net. The spec's destroy-scenario assertions live in
  `cleanup` because on the passing path (the only path where the spec's Pass
  bar applies) `cleanup` runs after `verify`.
Key/credential sourcing: the scenario needs no Ascender API access at all —
it drives the role directly with extra vars, mirroring what the
`create_rocky10_vm` template does.

**D5 — Autostart baseline commits first.**
The working-tree fix (duplicate `autostart` key removed;
`libvirt_vm_autostart: true` default) is committed before any test work, so
every subsequent commit — and the specs' autostart scenarios — are written
against the corrected behavior. The `vm-live` autostart asserts are the
regression guard for this class of bug (a duplicate YAML key silently
revert the effective value without failing syntax checks).

**D6 — Docs follow the code, in the same change.**
README: rewrite the layout list (`ascender_as_code.yml`,
`build_inventory.yml`, `custom_credentials.yml`, `create_rocky_vm.yml`,
`deploy_prometheus.yml`, `roles/` including `libvirt_vm` and the vendored
monitoring roles, `inventory/hosts.yml` and its groups,
`tasks/wait_visible.yml`), add the collection bootstrap step
(`ansible-galaxy collection install -r collections/requirements.yml` —
`collections/ansible_collections/` is an install artifact, only
`requirements.yml` is tracked), document the `create_rocky10_vm` survey, and
replace the test section with the full matrix: three fast local scenarios
(two stub-backed: `default`, `exhaust`; one stub-less: `vm-contract`) and
two gated lab scenarios (`live`, `vm-live`) with their gates and rough
runtimes. AGENTS.md: extend the Test commands section with `vm-contract`
(local, fast) and `vm-live` (gated, lab-VM-creating, same care as `live`),
and correct the section's opening claims — "the two stub-backed ones" becomes
the three local scenarios (two stub-backed, one stub-less), and the
control-plane-playbooks-only scope is widened to cover the `libvirt_vm` role
scenarios. Correct the stale "Placeholder" comment above
`playbook: "deploy_prometheus.yml"` in `ascender_as_code.yml` to state what
the line is.

**D7 — `.bk` removal.**
Delete `roles/libvirt_vm/tasks/main.yml.bk` and
`roles/libvirt_vm/defaults/main.yml.bk` (and untrack) and add `*.bk` to
`.gitignore`. They are mid-edit backups that have already drifted from
`main.yml` (different regexes, a broken line) and will keep drifting.

## Test Strategy

Runner: Molecule 26.11.0 on ansible-core 2.19.11, driven from the repo root
(see `README.md` → Development). Every spec's Test Requirement block names
its own `ID`, `File`, `Command`, and `Pass`; the commands below are the whole
matrix. The `vm-live` blocks inherit the gate variables described here rather
than repeating them.

| Scenario | Command | Runner / gate |
|----------|---------|---------------|
| `default` (stub-backed) | `molecule test -s default` | Local; stub started by `prepare` |
| `exhaust` (stub-backed) | `molecule test -s exhaust` | Local; `MOLECULE_STUB_SOURCE_NEVER_VISIBLE=1` |
| `vm-contract` (stub-less) | `molecule test -s vm-contract` | Local; no API, no libvirt |
| `live` (gated) | `molecule test -s live` | `CONTROLLER_HOST` allowlist + live credentials |
| `vm-live` (gated) | `molecule test -s vm-live` | `VM_LIVE_HOST` allowlist + `VM_LIVE_PUBKEY_FILE` + `VM_LIVE_SSH_KEY` |

`vm-live` requires both key files to exist, with the private key outside the
working tree; its shared `gate.yml` fails early with a named reason when a
variable is missing or the host is not allowlisted. The scenario creates and
destroys `vm-live-a`/`vm-live-b` (plus a transient `vm-live-orphan` overlay),
so it is run only when intentionally testing against the lab, exactly like
`live`.

## Risks / Trade-offs

- [Stub survey/credentials semantics diverge from the real API] → The
  module's comparisons are dict-equality against verbatim-stored bodies, so
  the stub's echo invariant covers them; the `live` scenario remains the
  authority for real-API behavior and is unchanged by this work.
- [`vm-live` is slow (A boots fully; B is defined and started, then cut
  short at the IP wait; roughly 10–20 minutes) and touches the lab] → It is
  gated behind the allowlist + key files, uses dedicated `vm-live-*` names,
  and is documented as run-when-intentional, exactly like `live`; the plain
  `molecule test` matrix stays fully local and fast.
- [The IP-timeout case depends on the first poll missing] → The one-attempt
  budget makes the intended failure overwhelmingly likely; if the guest
  agent answers on that first poll the role proceeds and verify fails
  loudly (the test fails, it does not pass vacuously), while cleanup still
  destroys B.
- [Lab drift breaks `vm-live` preconditions (template renamed, bridge down,
  a `vm-live-*` VM left behind)] → `prepare` asserts each precondition and
  fails early with the specific missing item; the README carries the manual
  recovery command (`state: absent` survey run or `virsh` undefine + disk
  removal).
- [A hard failure (SSH drop mid-create) skips the rescue] → `cleanup`
  re-destroys both names idempotently whenever the scenario runs again; the
  README documents the manual equivalent.
- [Verify now encodes the playbook's constants (survey ranges, credential
  names)] → Intended: a playbook edit that drifts the survey from the role's
  validation bounds fails the local suite in a minute instead of surfacing
  as a lab failure.
- [Two VMs in `vm-live` doubles lab churn for the autostart-off and
  IP-timeout variants] → Accepted: both are part of the contract the specs
  pin, and the scenario runs rarely; cutting VM B is a one-line scope
  reduction if the lab can't spare it (the two spec scenarios would then
  lose their tests and be noted in the validation report).

## Migration Plan

No data or API migration; sequential commits, each independently
revertable, no lab impact until step 4 is run deliberately:

1. Commit the autostart baseline (D5).
2. Stub extension + default verify (D1, D2) → `molecule test -s default`
   green (happy path + idempotence now cover the credential type and both
   templates).
3. `vm-contract` scenario (D3) → `molecule test -s vm-contract` green,
   fully local.
4. `vm-live` scenario (D4) → authored but inert until run; execute once
   deliberately against the lab to validate the whole create/verify/destroy
   cycle, then it stays available for re-runs.
5. Docs + `.bk` hygiene (D6, D7).

Rollback at any step is `git revert` of that commit; the lab is only ever
touched by step 4's explicit run.
