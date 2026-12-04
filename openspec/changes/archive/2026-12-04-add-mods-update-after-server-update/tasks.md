# Tasks

## 1. `rust_server` role and local contract scenario

Design D1-D5; spec `rust-server-update` (T-RUST-SERVER-UPDATE-008, modified T-005, and the `u`-scoped wording of T-006/007 — a spec-text-only change merged at archive, no implementation task).

- [x] 1.1 Add the `mu` task to `roles/rust_server/tasks/main.yml` immediately after "Display update summary": `ansible.builtin.shell: "{{ rust_server_bin }} mu"` with task-level `when: rust_update_available` and no `register`/`failed_when`/`changed_when` overrides (design D1/D2/D3 — a failing `mu` fails the role via default shell behavior). Correct the role's header comment, which currently claims the `u` task is "the role's only mutating task". Verify: `ansible-playbook rust_update.yml --syntax-check` passes; the new task sits after the summary task and is gated at task level.
- [x] 1.2 Extend the `molecule/rust-update/files/rustserver` stub with a `mu` subcommand case: emit a fixed mods-update line and rely on the existing per-case invocation logging (design D4); update the usage string (`<cu|u|mu>`) and the header comment. Verify: invoking the stub directly with a control file (a `case=` line set) appends `mu` to the case log and prints the line; an unknown subcommand still exits 2.
- [x] 1.3 Extend `molecule/rust-update/verify.yml` with T-RUST-SERVER-UPDATE-008 — every update-available case's captured invocations contain `mu` positioned after `u` — and extend the up-to-date assertion to require no `mu` invocation as well (modified T-005); refresh the covered-ID comments in `verify.yml`, `converge.yml`, and `molecule.yml` from T-001..007 to T-001..008, including `converge.yml`'s header scenario count ("the seven spec scenarios" → eight) and its per-case ID map (-008 on the three update-available cases; the up-to-date entry's -005 note gains the `mu` absence) (design D5). The case matrix is unchanged. Verify: `molecule test -s rust-update` exits 0 and asserts T-RUST-SERVER-UPDATE-001 through -008.

## 2. Documentation

Precedent: the archived `add-rust-server-update` change's task 4.1 updated both docs when the scenario gained coverage.

- [x] 2.1 Update the docs that describe the scenario: `README.md` (the `rust-update` test-matrix row — the contract now includes the mods-update tail — and the layout descriptions of `rust_update.yml` and the `rust_server` role, which currently stop at detection-and-apply) and `AGENTS.md` (the Molecule section's `rust-update` scope sentence). Documentation upkeep mapping to the docs surface of the full spec set rather than a single delta requirement (cf. task 3.1). Verify: the documented commands match the specs' `Command` fields exactly, and no stale "only mutating task" or T-001..007-range text remains in the docs or scenario comments.

## 3. Integration check

- [x] 3.1 Run the full local suite and confirm green (integration smoke check — it maps to the full spec set rather than a single requirement). Verify: `molecule test -s default`, `-s exhaust`, `-s vm-contract`, and `-s rust-update` each exit 0.

## Workflow follow-up

- Gated live acceptance (touches the real host, not part of tracked tasks): run `rust_update.yml` against `rust.jebucha.com` to confirm the real `mu` behavior — output shape, any server state it requires, and whether a restart is needed for updated mods to take effect (design Risks). Extends the existing stub-fidelity acceptance check from the archived change.
- After the project's review requirements are satisfied (`/opsx-validate` in a fresh session), archive the change, then verify the archived result.
- After archive, refresh the `rust-server-update` main spec's Purpose to mention the mods-update step — the archive merge adds/modifies requirements but does not rewrite Purpose (precedent: the `add-rust-server-update` post-archive Purpose refresh).
- No version bump: the repo carries no versioned app (no `pyproject.toml`).
