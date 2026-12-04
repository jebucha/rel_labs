# Proposal

## Why

The `rust_server` role applies server updates through the `rustserver` CLI's `u` subcommand but never touches the server's installed mods/add-ons, so no control-plane job keeps them current — a server updated via `update_rust_server` can run a new binary against stale mods. The operator's requirement is that every `u` run is always followed by `mu` (mods-update) on completion, so one job launch leaves both the server and its mods up to date.

## What Changes

- Add a task to `roles/rust_server/tasks/main.yml` that runs `{{ rust_server_bin }} mu` after the update-summary task, gated by the same task-level `when: rust_update_available` condition as `u` and the summary: `mu` runs only after `u` ran and succeeded, and a failing `mu` fails the role (default shell behavior). Up-to-date runs still apply nothing — neither `u` nor `mu` runs — so the zero-changed contract is preserved.
- Modify the `rust-server-update` capability: add a requirement that the mods-update subcommand follows every server update (new scenario T-RUST-SERVER-UPDATE-008), modify the "Conditional update application" requirement so its up-to-date scenario covers `mu` as well — its current rationale calls `u` "the role's only mutating task", which stops being true — and modify the "Update run summary" requirement so its failing-subcommand clause is scoped to `u` (once `mu` exists, the unscoped term "update subcommand" is ambiguous: `mu` fails the role after the summary, not before).
- Extend the `molecule/rust-update` scenario: the `rustserver` stub gains a `mu` subcommand (records the invocation in the per-case log, emits a fixed output line; no new control-file mode), and `verify.yml` asserts `mu` recorded after `u` on the update-available cases and absent on the up-to-date case. The case matrix is unchanged — the four existing cases already sit on both sides of the gate.
- Update the role's header comment (it also claims `u` is the only mutating task), the scenario's covered-ID comment ranges (T-001..007 → T-001..008), and the `README.md` / `AGENTS.md` descriptions of the `rust-update` scenario.
- No change to the `update_rust_server` job template, the playbook, the inventory, or any Ascender object. No breaking changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rust-server-update`: gains the mods-update-after-server-update behavior — a new requirement that the role runs the `mu` subcommand after every `u` run it performs (T-RUST-SERVER-UPDATE-008) — and its "Conditional update application" requirement is modified so the up-to-date scenario covers the skipped `mu` invocation and the zero-changed rationale names both mutating tasks; its "Update run summary" requirement is modified to scope the failing-subcommand clause to `u`.

## Impact

- `roles/rust_server/tasks/main.yml`: one new `mu` task after the summary task; the header comment's "only mutating task" claim updated.
- `molecule/rust-update/files/rustserver`: `mu` subcommand (invocation logging + fixed output line; usage string updated).
- `molecule/rust-update/verify.yml`: new T-RUST-SERVER-UPDATE-008 assertions (ordering of `mu` after `u` per case; absence on the up-to-date case folded into the T-005 assertion); ID-range comments updated in `verify.yml`, `converge.yml`, and `molecule.yml`.
- `README.md` and `AGENTS.md`: the `rust-update` scenario's description gains the mods-update contract.
- `openspec/specs/rust-server-update/spec.md`: receives this change's delta at archive; its Purpose is then refreshed to mention the mods step, following the precedent set by the just-archived `add-rust-server-update` change.
- No new dependencies. The `rustserver` CLI and the `rust.jebucha.com` host are external prerequisites, unchanged by this work.
