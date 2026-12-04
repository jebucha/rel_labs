# Proposal

## Why

The lab runs a Rust dedicated server (`rust.jebucha.com`) that must be kept up to date. A `rust_update.yml` playbook and a `rust_server` role that check for and apply updates through the `rustserver` CLI already exist (drafted, not yet committed), and the host is already in the inventory — but the feature is not wired into the Ascender control plane, and its update-detection behavior is neither specified nor tested. This change makes the feature a first-class, verifiable part of the control plane.

## What Changes

- Add an `update_rust_server` job template to the `ascender_as_code.yml` entry point: job type `run`, organization `20031`, project `rel_labs`, inventory `20031 Inventory`, playbook `rust_update.yml`, credential `ascender_machine_key`, `allow_simultaneous: false`, and `ask_job_type_on_launch: true`.
- Specify the `rust_server` role's check-and-apply behavior as a new capability: run `rustserver cu`, strip ANSI escapes, detect the `Update available` marker, expose a `rust_update_available` fact, display it as lowercase `true`/`false`, run `rustserver u` only when an update is available, and print a one-line update summary.
- Add a requirement for the `update_rust_server` job template to the existing `ascender-control-plane-objects` capability.
- Add stub-backed test coverage: extend `molecule/default` to assert the new job template, and add a local scenario that exercises the role's detection/apply logic against a stubbed `rustserver` binary.
- Cleanup: add `changed_when: false` to the role's read-only `rustserver cu` task so an up-to-date run reports zero changed tasks, and move the update-summary task's `when: rust_update_available` from the debug module's arguments to task level (its current placement is rejected by ansible-core and fails every run).
- No breaking changes. The `rustserver` CLI and the `rust.jebucha.com` host are external prerequisites, unchanged by this work.

## Capabilities

### New Capabilities
- `rust-server-update`: the `rust_server` role's update-detection and conditional-apply behavior on a Rust dedicated-server host — how it decides an update is available from `rustserver cu` output and what it does when one is.

### Modified Capabilities
- `ascender-control-plane-objects`: gains a requirement for the new `update_rust_server` job template (job type, organization/project/inventory, playbook target, credential, `allow_simultaneous` false, and `ask_job_type_on_launch`).

## Impact

- `ascender_as_code.yml`: one new `ctrliq.ascender.job_template` task.
- `roles/rust_server/defaults/main.yml`: new `rust_server_bin` default (the check and update tasks reference it).
- `roles/rust_server/tasks/main.yml`: `changed_when: false` on the check task; the summary task's `when` moved to task level.
- `molecule/default/verify.yml` (and scenario config): assertions for the new job template.
- A new local molecule scenario for the role's detection/apply logic (stubbed `rustserver`).
- `README.md` and `AGENTS.md`: the scenario/job-template counts and layout lists updated for the new scenario and template.
- The pre-existing, uncommitted `rust_update.yml`, `roles/rust_server/`, and the `inventory/hosts.yml` host entry are finalized/committed as part of this change.
- No new dependencies and no API changes.
