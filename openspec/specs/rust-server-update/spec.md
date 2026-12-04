# rust-server-update Specification

## Purpose

Defines how the `rust_server` role decides whether a Rust dedicated server has an available update and applies it: it runs the `rustserver` CLI's check-update subcommand, detects the update marker in the (possibly ANSI-coloured) output, conditionally runs the update subcommand, and reports the outcome.

## Requirements

### Requirement: Update availability detection
The role SHALL run the rustserver CLI's check-update subcommand (`cu`), strip ANSI escape sequences from its standard output, and set the fact `rust_update_available` to true only when the cleaned output contains a line that is exactly `Update available` (case-insensitive, matched across lines). The role SHALL display the fact in lowercase (`true` or `false`).

#### Scenario: Check output reports an update
- **GIVEN** the stubbed rustserver's `cu` output contains a line reading `Update available`
- **WHEN** the role runs the check-update subcommand
- **THEN** `rust_update_available` is true and the role displays `rust_update_available: true`
- **ID**: T-RUST-SERVER-UPDATE-001
- **File**: molecule/rust-update/verify.yml::T-RUST-SERVER-UPDATE-001
- **Command**: molecule test -s rust-update
- **Pass**: Molecule exits 0 and the verify step asserts the fact is true and the lowercase `true` display is present

#### Scenario: Check output reports no update
- **GIVEN** the stubbed rustserver's `cu` output contains no `Update available` line
- **WHEN** the role runs the check-update subcommand
- **THEN** `rust_update_available` is false and the role displays `rust_update_available: false`
- **ID**: T-RUST-SERVER-UPDATE-002
- **File**: molecule/rust-update/verify.yml::T-RUST-SERVER-UPDATE-002
- **Command**: molecule test -s rust-update
- **Pass**: Molecule exits 0 and the verify step asserts the fact is false and the lowercase `false` display is present

#### Scenario: ANSI escape sequences do not defeat detection
- **GIVEN** the stubbed rustserver's `cu` output wraps the `Update available` line in ANSI colour/escape codes
- **WHEN** the role strips ANSI escapes and searches the cleaned output
- **THEN** `rust_update_available` is true
- **ID**: T-RUST-SERVER-UPDATE-003
- **File**: molecule/rust-update/verify.yml::T-RUST-SERVER-UPDATE-003
- **Command**: molecule test -s rust-update
- **Pass**: Molecule exits 0 and the verify step asserts detection succeeds on ANSI-wrapped output

### Requirement: Conditional update application
The role SHALL run the rustserver CLI's update subcommand (`u`) only when `rust_update_available` is true. When no update is available the role SHALL skip the update subcommand, and the read-only check SHALL report no change so an up-to-date run reports zero changed tasks.

#### Scenario: Update available is applied
- **GIVEN** `rust_update_available` is true
- **WHEN** the role reaches the update step
- **THEN** the role runs the `u` subcommand (the stub records the invocation) and the update task reports change
- **ID**: T-RUST-SERVER-UPDATE-004
- **File**: molecule/rust-update/verify.yml::T-RUST-SERVER-UPDATE-004
- **Command**: molecule test -s rust-update
- **Pass**: Molecule exits 0 and the verify step asserts the stub recorded a `u` invocation for the update-available case — the update task's change reporting is the shell default, so the recorded invocation is the evidence it reported change

#### Scenario: Up-to-date server applies nothing
- **GIVEN** `rust_update_available` is false
- **WHEN** the role reaches the update step
- **THEN** the role skips the `u` and `mu` subcommands (the stub records neither invocation) and the run reports zero changed tasks
- **ID**: T-RUST-SERVER-UPDATE-005
- **File**: molecule/rust-update/verify.yml::T-RUST-SERVER-UPDATE-005
- **Command**: molecule test -s rust-update
- **Pass**: Molecule exits 0; the verify step asserts the case-scoped stub log records no `u` or `mu` invocation for the up-to-date case — with the check task pinned unchanged (`changed_when: false`) and both mutating tasks (`u`, `mu`) gated on the fact, that absence is the up-to-date run's zero-changed evidence

### Requirement: Update run summary
When the update subcommand (`u`) runs, the role SHALL display a one-line summary containing the exit code, the wall-clock elapsed time, and SteamCMD's `Success! App` line, or a fallback message when the update output contains no such line. A failing `u` subcommand fails the role before the summary displays, so the exit code the summary reports is always zero. Here "update subcommand" means `u` only — `mu` runs after the summary (see "Mods update follows server update").

#### Scenario: Summary reports the success line
- **GIVEN** the `u` subcommand's output contains a `Success! App` line
- **WHEN** the role displays the update summary
- **THEN** the summary line includes the exit code, the elapsed time, and the `Success! App` line
- **ID**: T-RUST-SERVER-UPDATE-006
- **File**: molecule/rust-update/verify.yml::T-RUST-SERVER-UPDATE-006
- **Command**: molecule test -s rust-update
- **Pass**: Molecule exits 0 and the verify step asserts the summary line carries `rc=0`, a duration in Ansible's `delta` format (matching `\d+:\d\d:\d\d(\.\d+)?`, e.g. `0:00:00.004452`), and the `Success! App` text

#### Scenario: Summary falls back when no success line is present
- **GIVEN** the `u` subcommand's output contains no `Success! App` line
- **WHEN** the role displays the update summary
- **THEN** the summary line includes the exit code, the elapsed time, and the fallback message `no success line found`
- **ID**: T-RUST-SERVER-UPDATE-007
- **File**: molecule/rust-update/verify.yml::T-RUST-SERVER-UPDATE-007
- **Command**: molecule test -s rust-update
- **Pass**: Molecule exits 0 and the verify step asserts the summary line falls back to `no success line found`

### Requirement: Mods update follows server update
When the role runs the rustserver CLI's update subcommand (`u`), it SHALL then run the CLI's mods-update subcommand (`mu`), so a single run leaves installed mods current alongside the server itself. The role SHALL run `mu` only when it has run `u`: when no update is available the role runs neither subcommand. A failing `mu` subcommand fails the role after the update summary has displayed.

#### Scenario: Mods update follows a server update
- **GIVEN** `rust_update_available` is true for the case (the stubbed `cu` output contains an `Update available` line)
- **WHEN** the role applies the update
- **THEN** the stub records an `mu` invocation positioned after the `u` invocation — the case's invocation list is ordered — and the case's role run completes without failure
- **ID**: T-RUST-SERVER-UPDATE-008
- **File**: molecule/rust-update/verify.yml::T-RUST-SERVER-UPDATE-008
- **Command**: molecule test -s rust-update
- **Pass**: Molecule exits 0 and the verify step asserts every update-available case's recorded invocations contain `mu` positioned after `u`
