# Tasks

## 1. `rust_server` role and local contract scenario

Design D2/D3/D4/D5/D6; spec `rust-server-update` (T-RUST-SERVER-UPDATE-001..007).

- [x] 1.1 Add a `rust_server_bin` role default (value `/home/rustserver/rustserver`) and switch both the `cu` and `u` tasks to `{{ rust_server_bin }}`. Verify: the default equals the current hardcoded path, both tasks reference the variable, and `ansible-playbook rust_update.yml --syntax-check` passes.
- [x] 1.2 Add `changed_when: false` to the `cu` task only (the `u` task keeps the default change reporting; no `check_mode: false` — design D5). Verify: `--syntax-check` passes; the up-to-date case exercised in 1.5 reports zero changed tasks.
- [x] 1.3 Move the summary task's `when: rust_update_available` from inside the `ansible.builtin.debug:` arguments to task level (design D6): its current placement is rejected by ansible-core as an unsupported parameter, failing every run, and `--syntax-check` does not catch it. Verify: `ansible-playbook rust_update.yml --syntax-check` passes; the real check is task 1.5's scenario run, where every case executes the role to completion.
- [x] 1.4 Create the stub `rustserver` script: it appends each invoked subcommand to a per-case log file — the case name travels with the control file the scenario writes — and emits `cu`/`u` output chosen by that control file. Verify: invoking the stub directly with sample control files (update-available, no-update, ANSI-wrapped, with/without `Success! App`) produces the expected output lines and per-case log entries.
- [x] 1.5 Add the `molecule/rust-update/` scenario (`molecule.yml` on the default driver with `managed: false`, a scenario-directory `roles` symlink mirroring `vm-contract` so the role resolves, `converge.yml` running the real role per case and capturing the fact, debug lines, and the case's stub-log invocations to state files, `verify.yml` asserting each case). Verify: `molecule test -s rust-update` exits 0 and asserts T-RUST-SERVER-UPDATE-001 through -007 — fact value and lowercase `true`/`false` display, ANSI-stripped detection, per-case stub-log `u` present/absent (the up-to-date case's absent `u`, with the check task pinned unchanged, is its zero-changed evidence), and summary success/fallback.

## 2. `update_rust_server` job template

Design D1; spec `ascender-control-plane-objects` (T-ASCENDER-CONTROL-PLANE-OBJECTS-005, -006).

- [x] 2.1 Add a third `ctrliq.ascender.job_template` task to `ascender_as_code.yml`: name `update_rust_server`, `job_type: run`, organization `20031`, project `rel_labs`, inventory `20031 Inventory`, playbook `rust_update.yml`, `credentials: [ascender_machine_key]`, `allow_simultaneous: false`, `ask_job_type_on_launch: true`. Verify: `ansible-playbook ascender_as_code.yml --syntax-check` passes.
- [x] 2.2 Extend `molecule/default/verify.yml` with the new template's full-field assertion (T-ASCENDER-CONTROL-PLANE-OBJECTS-005) and confirm the idempotence step covers the new template task (T-ASCENDER-CONTROL-PLANE-OBJECTS-006). Verify: `molecule test -s default` exits 0, including the built-in idempotence step reporting zero changed tasks.

## 3. Integration check

- [x] 3.1 Run the full local suite and confirm green (integration smoke check — it maps to the full spec set rather than a single requirement). Verify: `molecule test -s default`, `-s exhaust`, `-s vm-contract`, and `-s rust-update` each exit 0.

## 4. Documentation

Precedent: archived change `2026-12-01-document-and-test-vm-bootstrap` (tasks 5.1/5.2) updated both docs when `vm-contract` was added.

- [x] 4.1 Update the docs and scenario comments that enumerate the scenarios, job templates, and layout: `README.md` (the test matrix gains `rust-update` — "Three run entirely locally" becomes four; "the two job templates" becomes three; the layout list gains `rust_update.yml`, `roles/rust_server`, and the `update_rust_server` template) and `AGENTS.md` (the Molecule section's scenario list and scope sentence gain `rust-update`). Also refresh the covered-test-ID comments in `molecule/default/molecule.yml` and `molecule/default/verify.yml`, which omit T-ASCENDER-CONTROL-PLANE-OBJECTS-005/-006 after task 2.2. Verify: the documented commands match the specs' `Command` fields exactly and no stale count or scope sentence remains.

## Workflow follow-up

- Review and commit the pre-existing untracked artifacts (`rust_update.yml`, `roles/rust_server/`) together with the `inventory/hosts.yml` host entry and this change's edits.
- Gated live acceptance (touches the real host, not part of tracked tasks): run `rust_update.yml` against `rust.jebucha.com` to confirm the stub's output shape matches the real `rustserver` CLI.
- Archive the change after the project's review requirements are satisfied, then verify the archived result.
- After archive, refresh the `ascender-control-plane-objects` main spec's Purpose to include the `update_rust_server` job template — the archive merge appends the new requirement but does not rewrite Purpose.
