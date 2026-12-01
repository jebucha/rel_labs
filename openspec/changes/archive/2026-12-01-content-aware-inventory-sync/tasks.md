# Tasks

## 1. Stub: `stale-hash` seed

- [x] 1.1 In `molecule/stub_ascender.py`, parameterize `_seed_source` with an optional `source_vars` (added to the seeded record only when given, so the `inventory` and `stale-source` seeds keep their exact field sets), add a `stale-hash` seed that reuses `_seed_inventory()` and seeds `20031-source` with `source_vars` set to `'{"hosts_hash": "<64 zero digits>"}'`, and update the unknown-seed error to `want inventory|stale-source|stale-hash`; verify by running the stub directly with `MOLECULE_STUB_SEED=stale-hash` and GETting `/api/v2/inventory_sources/`: the `20031-source` record is present with the zeroed `hosts_hash` in its `source_vars`, and the `inventory` and `stale-source` seeds still return byte-identical records to before

## 2. Playbook and verification

- [x] 2.1 In `build_inventory.yml`, add `source_vars: { hosts_hash: "{{ lookup('file', 'inventory/hosts.yml') | hash('sha256') }}" }` to the `Add 20031 inventory source` task and extend the rationale comment above the registered task with a sentence that the hash of the referenced file rides in `source_vars` so a content-only edit surfaces as a source change; verify with `molecule test -s default` passing end to end — converge creates the source carrying the hash and the idempotence step re-runs with zero changed tasks (this also proves the `file` lookup's path resolution under Molecule)
- [x] 2.2 In `molecule/default/verify.yml`, extend the shared assertion block with the -009 check — `source.source_vars | from_json.hosts_hash` equals the sha256 of `{{ lookup('env', 'MOLECULE_PROJECT_DIRECTORY') }}/inventory/hosts.yml` (repo-absolute, mirroring the scenario's existing use of that env var — and never a hardcoded hash) — and add `T-ASCENDER-INVENTORY-BOOTSTRAP-009` to the file's header ID list; verify with `MOLECULE_STUB_SEED=stale-hash molecule test -s default` passing (converge patches the stale hash and fires a new, non-failed update job), and with the other variants still passing: `molecule test -s default`, `MOLECULE_STUB_SEED=inventory molecule test -s default`, `MOLECULE_STUB_SEED=stale-source molecule test -s default`, `molecule test -s exhaust`

> **Verification note (2.1 / 2.2):** all prescribed Molecule runs pass — `molecule test -s default`, and with `MOLECULE_STUB_SEED` = `inventory` / `stale-source` / `stale-hash`, plus `molecule test -s exhaust` (each `successful` / `failed=0`). The `-009` verify assertion (`(source.source_vars | from_json).hosts_hash == expected_hosts_hash`) holds in every variant; the `idempotence` step reports zero changed tasks, proving the `source_vars` hash round-trips byte-exactly on the stub.
>
> **Cross-change dependency:** these scenarios pass only *together with* the `document-and-test-vm-bootstrap` change. That change is being developed in the same working tree and added the stub `credential_types` / `credentials` / `job_templates` association endpoints that `ascender_as_code.yml` needs; it also rewrote `molecule/default/verify.yml` (adding `T-ASCENDER-CONTROL-PLANE-OBJECTS-*` assertions), which clobbered this change's `-009` contribution and had to be re-merged. Consequence: this change's `default`-scenario verification is not self-contained — applied on its own, the stub would still fail at `custom_credentials.yml` (the pre-existing gap this change does not fix). Coordinate the two changes when committing/archiving.

## 3. Live integration check

- [x] 3.1 Push the change, refresh the rel_labs project on the lab Ascender, and run the gated `molecule test -s live` (destructive by design — allowlisted in `molecule/live/prepare.yml`); verify its built-in idempotence step reports zero changed tasks against the real API — the byte-exact `source_vars` round-trip the stub's verbatim echo cannot prove — and that the re-bootstrapped lab inventory's `20031-source` update job is non-failed (the run also lands the pending `d1` edit into the inventory)

## Workflow follow-up

- Validate in a fresh session with a model that did not write the code (`/opsx-validate`); reports land under `openspec/changes/content-aware-inventory-sync/validations/`.
- Confirm at archive time that no app version bump is warranted — the change touches playbooks and scenarios only, not the Python app.
- Archive the change after validation passes.
