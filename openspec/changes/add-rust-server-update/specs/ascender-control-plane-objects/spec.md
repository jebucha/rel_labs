# Spec Delta

## ADDED Requirements

### Requirement: Rust server update job template
The entry point SHALL create a job template named `update_rust_server` of job type `run` in organization `20031`, project `rel_labs`, inventory `20031 Inventory`, targeting playbook `rust_update.yml` with the `ascender_machine_key` credential, disallowing simultaneous runs, and asking for the job type on launch.

#### Scenario: Fresh run creates the Rust update job template
- **GIVEN** the `update_rust_server` job template does not exist
- **WHEN** the playbook is run via the `ascender_as_code.yml` entry point
- **THEN** the template exists with job type `run`, organization 20031, project `rel_labs`, inventory `20031 Inventory`, playbook `rust_update.yml`, the single credential `ascender_machine_key`, `allow_simultaneous` false, and `ask_job_type_on_launch` true
- **ID**: T-ASCENDER-CONTROL-PLANE-OBJECTS-005
- **File**: molecule/default/verify.yml::T-ASCENDER-CONTROL-PLANE-OBJECTS-005
- **Command**: molecule test -s default
- **Pass**: Molecule exits 0; the verify step asserts against the (stub) Ascender API that the template exists with job type `run`, organization 20031, project `rel_labs`, inventory `20031 Inventory`, playbook `rust_update.yml`, credentials exactly `ascender_machine_key`, `allow_simultaneous` false, and `ask_job_type_on_launch` true

#### Scenario: Rust update job template re-run reports no change
- **GIVEN** the `update_rust_server` job template already exists with the configured fields
- **WHEN** the playbook is run again via the `ascender_as_code.yml` entry point
- **THEN** the job template task reports no change and the scenario's idempotence step passes with zero changed tasks
- **ID**: T-ASCENDER-CONTROL-PLANE-OBJECTS-006
- **File**: molecule/default/molecule.yml::idempotence
- **Command**: molecule test -s default
- **Pass**: Molecule exits 0 and its built-in idempotence step re-runs converge against the still-running stub with zero tasks reporting changed, including the new `update_rust_server` job template task
