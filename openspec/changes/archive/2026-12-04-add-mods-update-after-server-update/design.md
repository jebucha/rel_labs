# Design

## Context

See proposal.md — Why. Current state (all committed; the `add-rust-server-update` change is archived at `openspec/changes/archive/2026-12-04-add-rust-server-update/`):

- `roles/rust_server/tasks/main.yml` runs `cu` (read-only, `changed_when: false`), detects `rust_update_available`, conditionally runs `u`, then displays a one-line summary pinned by T-RUST-SERVER-UPDATE-006/007. Both CLI tasks invoke `{{ rust_server_bin }}`.
- `molecule/rust-update` runs the real role per case against the scenario-local `rustserver` stub, which appends each invoked subcommand to a per-case log (`case=...` in the control file selects the log) and emits `cu`/`u` output chosen by `cu_mode`/`u_mode`. Four cases cover T-001..007; converge aborts on any case failure — no expect-fail case exists.
- The main spec `rust-server-update` exists with the three requirements from the archived change. T-005's Pass rationale calls `u` "the role's only mutating task"; the role's own header comment says the same. Both become false once `mu` exists.
- The harness treats the stub's invocation log as the evidence of task execution and change reporting (the shell module's default change reporting is why a recorded `u` invocation is T-004's evidence).

## Goals / Non-Goals

**Goals:**
- Make `mu` a mandatory tail of the `u` path: it runs only when `u` ran and succeeded, and its failure fails the role.
- Preserve the up-to-date zero-changed contract with no new harness machinery.
- Pin the ordering (`mu` after `u`) and the up-to-date absence in the existing local scenario.

**Non-Goals:**
- No independent mods-update path (separate job template, flag, or schedule) — the coupling to `u` is the operator's requirement.
- No failing-`mu` scenario: exercising it needs an expect-fail case the harness does not have (not even for a failing `u`); the requirement text pins the failure contract, and the fail-fast is default shell behavior, not new logic.
- No change to the summary task's content (T-006/007 stay byte-identical), the case matrix, the control-file schema, the job template, or the playbook.
- No stub control-file mode for `mu` output — nothing asserts it.

## Decisions

### D1 — `mu` runs after the summary task, under the same gate
The new task sits after "Display update summary" with task-level `when: rust_update_available`, the same gate as `u` and the summary. Rationale: (a) T-006/007 pin the summary's exact content — inserting `mu` between `u` and the summary would force re-pinning those assertions for no behavioral gain; (b) observability — if `mu` fails, the operator has already seen the successful server update's `rc`/delta/`Success! App` line in stdout before the failure. Alternatives: `mu` before the summary (a `mu` failure would hide the server-update summary; the summary's `server_updating` reference stays clean either way, but the ordering buys the observability above); gate on `server_updating`'s registered result instead of the fact (equivalent in effect — a failed `u` aborts the play before `mu` under fail-fast — but the fact gate mirrors the two existing gated tasks and keeps the role's gating style uniform).

### D2 — fail-fast carries over; "upon completion" holds by construction
A plain shell task with no `failed_when` override: a non-zero rc fails the play, the same species as `u` (whose failure the existing spec pins as "fails the role before the summary displays"). Because a failed `u` aborts the play, `mu` can only run after a successful `u` — the operator's "upon completion" requirement holds without extra plumbing. A failing `mu` fails the role after the summary has displayed (D1, rationale (b)); the spec states this and no scenario exercises it (Non-Goals).

### D3 — `mu` keeps the shell default change reporting; update runs report two changed tasks
`mu` mutates (it updates installed mods), so `changed_when: false` would misreport. Nothing pins the changed-task count on update-available runs — only the up-to-date zero-changed contract — so this breaks no spec or test; the PLAY RECAP will show `changed=2` on those runs, which is honest reporting for two mutating tasks. The stale "only mutating task" claims must be corrected wherever they live: the delta modifies T-005's Pass (the main-spec text), and a task updates the role header comment.

### D4 — stub extension without a control-file mode
The stub gains a `mu` case: it records the invocation in the per-case log (the existing mechanism — `printf '%s\n' "$subcommand" >> log-$case.txt` already covers any subcommand once the `case` block accepts it) and emits a fixed line (e.g. `Updating mods...`). No `mu_mode`: the invocation log is the only asserted evidence for `mu`, and a mode with no assertion behind it is test surface that can rot. The usage string becomes `<cu|u|mu>`.

### D5 — one new scenario; the up-to-date absence folds into T-005
The stub log is ordered (one subcommand per line, appended in invocation order), so T-008 asserts each update-available case's invocation list contains `mu` at an index after `u` — a positional assertion on the captured `invocations` list, no new capture machinery. The up-to-date side is deliberately not a new scenario ID: MODIFIED T-005 already owns "up-to-date applies nothing", and extending its THEN/Pass to "no `u` or `mu` invocation" keeps one scenario per contract point; a separate -009 would duplicate it. All three update-available cases (plain, ANSI, no-success) share the same gate, so T-008's assertion applies to all three — the `cu`/`u` output modes do not change when `mu` runs.

## Test Strategy

`molecule test -s rust-update` carries the load: the four existing cases run the real role against the scenario-local stub, and T-008 asserts each update-available case's invocation log contains `mu` positioned after `u`, while the up-to-date case's T-005 assertion covers the `mu` absence (D5) — no new harness machinery. The full local suite (`default`, `exhaust`, `vm-contract`, `rust-update`) is the integration smoke check (task 3.1). The gated live run of `rust_update.yml` against `rust.jebucha.com` remains the acceptance check for the real `mu` behavior (Risks); it is not a tracked test.

## Risks / Trade-offs

- [The real CLI's `mu` behavior is unobserved — output shape, whether it needs a specific server state (stopped/started), whether a restart is required for updated mods to take effect] → Same mitigation as the archived change: the gated live run of `rust_update.yml` against `rust.jebucha.com` is the acceptance check. The risk is narrower than for `cu`/`u` because only the invocation is asserted, not `mu`'s output; if the real `mu` requires a server state the wrapper does not manage itself, the live run surfaces it and the fix lands in the wrapper, not the role.
- [The `mu` failure mode is untested] → The requirement text pins the contract and the fail-fast is default shell behavior; an expect-fail case would require harness changes this change deliberately avoids (Non-Goals). Revisit if a failing `mu` is ever observed live.
- [Update-available runs now report `changed=2`] → No spec pins the count; the PLAY RECAP change is honest. The idempotence step of `molecule/default` is unaffected (the job template task is unchanged).

## Migration Plan

Additive only. Apply order: role task + header comment → stub `mu` case → `verify.yml` assertions and ID-range comments (`verify.yml`, `converge.yml`, `molecule.yml`) → docs (`README.md`, `AGENTS.md`). Rollback: remove the `mu` task from the role and revert the stub/verify edits; no live object is mutated. The next `update_rust_server` launch picks up the new role from the playbook — no Ascender-side change. No version bump: the repo carries no versioned app (no `pyproject.toml`).
