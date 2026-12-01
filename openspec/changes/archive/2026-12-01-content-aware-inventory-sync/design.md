# Design

## Context

The `Update 20031 inventory` task is gated by `when: inv_source_result is changed` (`build_inventory.yml:97`). That gate is the *only* idempotence guard, because `inventory_source_update` unconditionally reports `changed: true` (it POSTs the source's update endpoint, no comparison — `inventory_source_update.py:122`). The gate currently opens only on attribute diffs of the source object, computed by `objects_could_be_different` over the fields the playbook sets — the referenced file's content is not among them.

Facts established during exploration:

- The playbook runs from a fresh project checkout: `/runner/project` in a job run (the observed task path), the repo root under Molecule. In both contexts the newly pushed `inventory/hosts.yml` is on local disk, relative to the playbook's directory.
- The lab Ascender API returns `source_vars` on inventory sources (string, `''` when unset) — the fork renamed AWX's `inventory_source_variables`, and the vendored `inventory_source` module already sends `dumps(dict)` under that key, so a value stored there round-trips through the module's create/update path.
- `update_on_launch: true` cannot cover content edits: it syncs only when a job targets the source's inventory, and the `ascender_as_code` template targets the "Default Inventory".

## Goals / Non-Goals

**Goals:**
- A content-only edit to `inventory/hosts.yml` (push + project refresh + run) re-triggers the source update, through the *existing* gate.
- Steady-state re-runs keep reporting zero changed tasks (T-…-007 unchanged).
- The re-trigger path is testable against the stub, per the project's scenario convention.

**Non-Goals:**
- Making `inventory_source_update` itself idempotent (collection change, rejected — see D1).
- Detecting changes to other files in the repo or to the project's other checkouts: the source syncs exactly one file; if `source_path` changes, the attribute diff already re-triggers (T-…-008).
- Retargeting the `ascender_as_code` template's inventory (chicken-and-egg at first bootstrap; couples control-plane runs to the target inventory).

## Decisions

### D1 — Content hash in the source's `source_vars`, not a new object, module change, or knob

The source task gains `source_vars: { hosts_hash: <sha256 of inventory/hosts.yml> }`. A content edit then changes a stored attribute of the source object, so the module's existing comparison reports changed and the existing gate opens — no new plumbing, no second condition. `source_vars` are applied to the sync job as extra vars; an inert `hosts_hash` key is harmless to the SCM sync plugin.

Alternatives considered:

- *Hash in `description`*: also round-trips (already set by the playbook), plain string — but overloads a human-facing UI field with machine state.
- *Hash in a separate object* (inventory variables, a label): needs a new object and an `or` in the gate — more plumbing, same detection.
- *Explicit `force_inventory_update` extra var in the gate*: smallest diff, but makes syncing a manual ritual after every edit — the surprise that started this change stays.
- *Idempotent `inventory_source_update`* (compare last-sync vs project-update times): collection change with fuzzy semantics (a failed project update, `update_cache_timeout` interaction) and it would still not see content that changed without a project update.

### D2 — Hash exactly the file the source points at

`lookup('file', 'inventory/hosts.yml') | hash('sha256')`, not a repo-wide or manifest hash: the sync's blast radius is that one file, and a moved file changes `source_path`, which T-…-008 already re-triggers. sha256 is built into Ansible's `hash` filter — no dependency.

Path resolution: the `file` lookup resolves relative to the playbook's directory (`build_inventory.yml` at the project root, `inventory/` a sibling), which holds in both contexts — Molecule (CWD is the scenario directory; the playbook-dir fallback applies) and `/runner/project` (CWD is the project directory). `molecule test -s default` is the executable check for this.

### D3 — Stub seed `stale-hash`

A third `MOLECULE_STUB_SEED` value: the inventory plus an existing `20031-source` carrying all the exact fields the playbook sets *except* `source_vars`, which holds `'{"hosts_hash": "<64 zero digits>"}'` — the JSON-string shape the module sends. The seed's `_seed_source` gains a `source_vars` parameter; the unknown-seed error message lists `stale-hash`.

The seed models "the file changed after the last sync" without touching the repo: converge must PATCH the hash and fire the update.

### D4 — Verification recomputes the hash

The T-…-009 verify block asserts, against the stub API: the source record's `source_vars` (parsed from JSON) has `hosts_hash` equal to the hash computed in verify from the checked-out `inventory/hosts.yml` (never a literal — the test must not rot when the file changes), and a non-failed update job record exists for `20031-source`, mirroring the existing T-…-001/008 assertions.

## Risks / Trade-offs

- [The real controller re-serializes the `source_vars` JSON (whitespace/key order) on write → byte diff every run → idempotence breaks on the live instance while the stub passes] → the live scenario's built-in idempotence step is the check and is required before archive; if it flaps, fall back to storing the hash in `description` (D1 alternative, plain string, no serialization).
- [The SCM sync plugin rejects the unknown `hosts_hash` extra var] → unlikely (vars pass through to the sync job; the plugin ignores unknowns); the live scenario runs a real sync and would surface it.
- [`inventory/hosts.yml` missing from the checkout when the playbook runs] → `lookup('file')` fails the run loudly. Accepted: the source references that file, so its absence breaks the sync anyway — failing earlier with a clear message is not a regression.
- [The hash is user-visible in the source's vars in the UI] → minor cosmetic cost, accepted in preference to polluting `description`.

## Migration Plan

Deploy is the normal flow: push, refresh the project, run `ascender_as_code`. The first converge after the change PATCHes the lab `20031-source` to carry `hosts_hash` and re-triggers one sync — the mechanism demonstrating itself, and it lands the lab inventory in the current state (picking up `d1` and any other pending edits).

Rollback: revert the playbook. `source_vars` becomes `None` again, the module omits it from the compared fields, and the gate returns to attribute-only behavior; the stored hash lingers as an inert extra var on the source. No data migration in either direction.
