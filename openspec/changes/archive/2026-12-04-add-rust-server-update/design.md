# Design

## Context

See proposal.md — Why. Current state:

- `rust_update.yml` (playbook) and `roles/rust_server/tasks/main.yml` exist but are untracked; the role hardcodes `/home/rustserver/rustserver` for both the `cu` (check-update) and `u` (update) subcommands.
- `inventory/hosts.yml` already lists `rust.jebucha.com` (192.168.4.236) under the `ubuntu` group; the playbook targets that host with `hosts: rust.jebucha.com`.
- `ascender_as_code.yml` bootstraps two job templates (`deploy_prometheus_server`, `create_rocky10_vm`) via `ctrliq.ascender.job_template`, each pinned by a requirement in `ascender-control-plane-objects` and asserted in `molecule/default/verify.yml` against the stub API (`molecule/stub_ascender.py`).
- The stub API is generic over job templates (name-resolving CRUD plus `credentials/` and `survey_spec/` endpoints), so a third template needs no stub changes.
- `libvirt_vm` is the in-repo precedent for a role that is tested locally without its real dependency (`molecule/vm-contract` runs the real role against localhost and captures results to state files), and for read-only query commands marked `changed_when: false`.

## Goals / Non-Goals

**Goals:**
- Wire `update_rust_server` into `ascender_as_code.yml` as the third job template, pinned by a spec requirement and asserted by `molecule/default`.
- Specify and locally test the `rust_server` role's detection / conditional-apply / summary behavior without a real Rust server or the real `rustserver` binary.
- Make an up-to-date run report zero changed tasks.

**Non-Goals:**
- No change to the `rustserver` CLI contract or to the playbook's `hosts: rust.jebucha.com` targeting.
- No scheduling/automation of updates — the job template is launch-driven like the existing two.
- No restructuring of the role beyond the edits below (check-task `changed_when`, binary path parameterization, summary-task `when` moved to task level).

## Decisions

### D1 — Job template shape
A third `ctrliq.ascender.job_template` task in `ascender_as_code.yml`, mirroring the existing two: name `update_rust_server`, `job_type: run`, organization `20031`, project `rel_labs`, inventory `20031 Inventory`, playbook `rust_update.yml`, `credentials: [ascender_machine_key]`, `allow_simultaneous: false`, `ask_job_type_on_launch: true`. No survey (the role takes no inputs). `allow_simultaneous: false` because two concurrent `rustserver u` runs against the same host is the one thing to prevent; `ask_job_type_on_launch` was an explicit user choice. The template task is idempotent like its siblings, so the default scenario's built-in idempotence step covers it (asserted explicitly as T-ASCENDER-CONTROL-PLANE-OBJECTS-006).

### D2 — Parameterize the rustserver binary path (`rust_server_bin`)
The role's two shell tasks currently hardcode `/home/rustserver/rustserver`. To test the real role locally, the binary path becomes a role default variable `rust_server_bin` (default `/home/rustserver/rustserver`, so production behavior is unchanged), and the tasks invoke `{{ rust_server_bin }} cu` / `{{ rust_server_bin }} u`.

Alternatives considered: (a) create a stub at the hardcoded path — `/home/rustserver` is root-owned and not writable by the test user; (b) duplicate the detection regex in `verify.yml` — copies the logic under test into the test and lets the two drift. Parameterizing matches the `vm-contract` precedent of running the real role and keeps the production default identical.

### D3 — Stub the `rustserver` binary, driven by a control file
A new local molecule scenario `rust-update` (default driver, `managed: false`, like `vm-contract`) replaces the binary with a scenario-local stub script. The stub:
- appends each invoked subcommand (`cu`/`u`) to a per-case log file — the case name travels with the control file — so each role run's invocations are isolated and `verify.yml` can assert `u` presence (update-available cases) or absence (up-to-date case) per case (D4, conditional-apply);
- emits `cu` output chosen by a control file the converge playbook writes before each role run — plain `Update available`, no-update text, or ANSI-wrapped `Update available` — and `u` output with or without a `Success! App` line.

The control-file (rather than env-var) drive keeps the role's tasks unchanged beyond D2 and mirrors the stub API's external-drive pattern. Output text is shaped to the real CLI's observed format (a bare `Update available` line; SteamCMD's `Success! App <appid>`), which is the main fidelity risk (see Risks).

### D4 — Capture-and-assert verification
Following `vm-contract`, the scenario's `converge.yml` runs the real role once per case (~4 runs covering the seven T-RUST-SERVER-UPDATE scenarios: update-available-plain, up-to-date, update-available-ANSI, update-without-success-line), each time writing the case's control file — its content plus the case name that selects the stub's per-case log (D3) — first, then copying the resulting `rust_update_available` fact, the relevant debug display lines, and the case's stub-log invocations into per-case state files under `.molecule/rust-update/`. `verify.yml` asserts: fact value and lowercase display form (001–003), stub-log `u` presence on the update-available cases (004 — the update task's change reporting is the shell default, so a recorded invocation is the evidence it reported change) and absence on the up-to-date case (005 — with the check task pinned unchanged (`changed_when: false`, D5) and `u` the role's only mutating task, the absent invocation is that case's zero-changed evidence), and summary-line content (006–007). The lowercase `true`/`false` form is asserted exactly as the role's debug task renders it — the contract the role's own comments cite.

### D5 — `changed_when: false` on the check task
The `cu` task mutates nothing; without `changed_when: false` every run reports `changed`, breaking the up-to-date zero-changed contract (T-RUST-SERVER-UPDATE-005) and polluting the PLAY RECAP. Same species as `libvirt_vm`'s read-only `virsh net-info`/`domifaddr` tasks. The `u` task keeps the default (it is the real mutation). No `check_mode: false`: in check mode the `cu` task skips and the role reports `rust_update_available: false` without failing — a benign no-op; check mode is not part of the role's contract (no scenario covers it).

### D6 — Summary task `when` at task level

The role's "Display update summary" task carries `when: rust_update_available` inside the `ansible.builtin.debug:` arguments. That is not a task keyword there: ansible-core rejects it as an unsupported parameter (`Unsupported parameters for (ansible.builtin.debug) module: when`), so the role fails on every run — and `--syntax-check` does not catch it. The fix is the relocation only: the same condition at task level, which is what must gate the summary off `server_updating` (undefined on up-to-date runs). The `rust-update` scenario's runs are the verification, not syntax check.

## Test Strategy

Two local scenarios carry the load; the specs' Test Requirement `File`/`Command` fields point at them:

- `molecule test -s default` (stub-backed): the control-plane contract — the two existing job templates plus the new `update_rust_server` (T-ASCENDER-CONTROL-PLANE-OBJECTS-005), with the scenario's built-in idempotence step covering -006 (D1).
- `molecule test -s rust-update` (stub-less): the `rust_server` role's seven scenarios (T-RUST-SERVER-UPDATE-001..007) against the scenario-local `rustserver` stub, captured-and-asserted per D3/D4.

The gated live run of `rust_update.yml` against `rust.jebucha.com` is the acceptance check for stub output fidelity (Risks); it is not a tracked test.

## Risks / Trade-offs

- [Stub output drifts from the real `rustserver` CLI] → The detection regex pins the exact marker (`^Update available$`, case-insensitive, multiline) and the summary pins SteamCMD's `Success! App`; a live run against the real host is the acceptance check. Keep the stub's strings in one place.
- [ANSI regex fragility — the role's own comments document a past backslash bug] → T-RUST-SERVER-UPDATE-003 exercises the escape-stripping path directly with ANSI-wrapped output.
- [`ask_job_type_on_launch: true` means a launch must confirm job type] → Intended (user choice); the template's stored `job_type` remains `run`.
- [`rust_server_bin` default typo would break the live playbook] → Default is the exact current hardcoded string; the default-scenario playbook lint plus one live confirmation covers it.

## Migration Plan

Additive only. Apply order: role edits (D2/D5/D6) → playbook/inventory commit → job template task → specs/tests. Rollback is removing the third task from `ascender_as_code.yml` and the (uncommitted) role/playbook/inventory changes; no existing object is mutated. No version bump is planned: this repo carries no versioned app (no `pyproject.toml`; AGENTS.md's uv/version sections describe a different stack).
