# Proposal

## Why

Editing the content of `inventory/hosts.yml` never refreshes the "20031 Inventory": the update task's gate (`when: inv_source_result is changed`) opens only when the inventory source *object's attributes* differ, by design, so steady-state re-runs stay idempotent. A content edit changes none of those attributes, so the sync is never re-triggered. This was observed for real: after pushing a new host (`d1`) to the repo, refreshing the project, and running the `ascender_as_code` job template, the source update was skipped and `d1` was absent from the inventory. `update_on_launch: true` does not cover it either — the `ascender_as_code` template targets the "Default Inventory", not the "20031 Inventory".

## What Changes

- `build_inventory.yml`: the `Add 20031 inventory source` task embeds a sha256 hash of the file the source points at (`inventory/hosts.yml`) in the source's `source_vars` (key `hosts_hash`). A content edit then changes a stored attribute of the source object, so the source task reports changed and the existing gate re-triggers the sync. Steady state: hash matches, no change, zero changed tasks — the idempotence contract is preserved.
- `molecule/stub_ascender.py`: a new `MOLECULE_STUB_SEED=stale-hash` seed — inventory plus an existing `20031-source` whose `hosts_hash` differs from the current file — so the re-trigger path is testable.
- `molecule/default/verify.yml`: verification for the new scenario — the source's `hosts_hash` equals the hash of the file on disk and a new update job record exists.
- No collection changes: `source_vars` is a native field of the Ascender API (confirmed against the lab: the source object returns it, currently empty), and the vendored `inventory_source` module already speaks that name.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `ascender-inventory-bootstrap`: gains a requirement that the playbook embeds the referenced inventory file's content hash in the source's `source_vars`, so a content edit re-triggers the source update; existing requirements (single-run convergence, visibility waits, naming, idempotent re-runs) are unchanged.

## Impact

- **Code:** `build_inventory.yml` (one task, plus the rationale comment above the registered task), `molecule/stub_ascender.py` (one new seed and the seed error message), `molecule/default/verify.yml` (one new scenario block).
- **Spec:** `openspec/specs/ascender-inventory-bootstrap/spec.md` gains one requirement and one scenario (T-ASCENDER-INVENTORY-BOOTSTRAP-009).
- **Lab state:** the next converge against the real Ascender PATCHes the lab `20031-source` to carry `source_vars` — a one-time attribute change that re-triggers one sync (the mechanism demonstrating itself).
- **Risk to verify live:** idempotence on the real API depends on the controller storing and returning the `source_vars` JSON string byte-identically (the stub's exact echo masks any re-serialization). The live scenario's built-in idempotence step is the check.
