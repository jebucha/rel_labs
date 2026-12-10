# ascender-control-plane-objects Specification

## Purpose

Defines the control-plane objects the `ascender_as_code.yml` entry point bootstraps in Ascender beyond the inventory chain — the `ssh_keys` custom credential type and the `deploy_prometheus_server`, `create_rocky10_vm`, and `update_rust_server` job templates, including the VM job template's survey contract — and their stub-backed verification.

## Requirements

### Requirement: SSH key credential type
The entry point SHALL create a custom credential type named `ssh_keys` of kind `cloud` with the input fields `pubkey`, `privkey`, and `privkeypass` (each marked secret) plus `keypair_name`, and an extra-vars injector exposing them as `public_key`, `private_key`, `privkey_pass`, and `keypair_label`.

#### Scenario: Fresh run creates the credential type
- **GIVEN** the `ssh_keys` credential type does not exist in Ascender
- **WHEN** the playbook is run via the `ascender_as_code.yml` entry point
- **THEN** the run finishes with all tasks succeeded and the credential type exists with the four fields, the three secret flags, and the extra-vars injector mapping
- **ID**: T-ASCENDER-CONTROL-PLANE-OBJECTS-001
- **File**: molecule/default/verify.yml::T-ASCENDER-CONTROL-PLANE-OBJECTS-001
- **Command**: molecule test -s default
- **Pass**: Molecule exits 0 and the `default` scenario recap shows every action successful; the verify step asserts against the (stub) Ascender API that `ssh_keys` exists with kind `cloud`, fields `pubkey`/`privkey`/`privkeypass` marked secret and `keypair_name` not, and extra-vars injectors `public_key`, `private_key`, `privkey_pass`, `keypair_label`

#### Scenario: Credential type re-run reports no change
- **GIVEN** the `ssh_keys` credential type already exists with the configured fields
- **WHEN** the playbook is run again via the `ascender_as_code.yml` entry point
- **THEN** the credential type task reports no change and the scenario's idempotence step passes with zero changed tasks
- **ID**: T-ASCENDER-CONTROL-PLANE-OBJECTS-002
- **File**: molecule/default/molecule.yml::idempotence
- **Command**: molecule test -s default
- **Pass**: Molecule exits 0 and its built-in idempotence step re-runs converge against the still-running stub with zero tasks reporting changed, including the credential type and both job template tasks

### Requirement: Prometheus job template
The entry point SHALL create a job template named `deploy_prometheus_server` of job type `run` in organization `20031`, project `rel_labs`, inventory `20031 Inventory`, targeting playbook `deploy_prometheus.yml` with the machine-key and API credentials.

#### Scenario: Fresh run creates the Prometheus job template
- **GIVEN** the `deploy_prometheus_server` job template does not exist
- **WHEN** the playbook is run via the `ascender_as_code.yml` entry point
- **THEN** the template exists with the configured job type, organization, project, inventory, playbook target, and credentials
- **ID**: T-ASCENDER-CONTROL-PLANE-OBJECTS-003
- **File**: molecule/default/verify.yml::T-ASCENDER-CONTROL-PLANE-OBJECTS-003
- **Command**: molecule test -s default
- **Pass**: Molecule exits 0; the verify step asserts against the (stub) Ascender API that the template exists with job type `run`, organization 20031, project `rel_labs`, inventory `20031 Inventory`, playbook `deploy_prometheus.yml`, and credentials `ascender_machine_key` and `ascender_api`

### Requirement: Rocky VM job template with survey
The entry point SHALL create a job template named `create_rocky10_vm` targeting `create_rocky_vm.yml` with machine-key and keypair credentials, disallowing simultaneous runs, and enabling a survey supplying the role's six inputs (`libvirt_vm_name`, `libvirt_vm_state`, `libvirt_vm_memory_mb`, `libvirt_vm_vcpus`, `libvirt_vm_disk_gb`, `libvirt_vm_bridge`) with the types, ranges, defaults, and choices given below. Its integer minimums SHALL not be below the role's validation lower bounds.

#### Scenario: Fresh run creates the VM job template with survey
- **GIVEN** the `create_rocky10_vm` job template does not exist
- **WHEN** the playbook is run via the `ascender_as_code.yml` entry point
- **THEN** the template exists targeting `create_rocky_vm.yml` with credentials `ascender_machine_key` and `ascender_2026_keypair`, `allow_simultaneous` false, and a survey spec carrying six questions: `libvirt_vm_name` (text, required), `libvirt_vm_state` (multiple choice `present`/`absent`, default `present`), `libvirt_vm_memory_mb` (integer, 1024–65536, default 2048), `libvirt_vm_vcpus` (integer, 1–16, default 2), `libvirt_vm_disk_gb` (integer, 20–500, default 30), and `libvirt_vm_bridge` (multiple choice `bridge0`/`bridge1`, default `bridge0`)
- **ID**: T-ASCENDER-CONTROL-PLANE-OBJECTS-004
- **File**: molecule/default/verify.yml::T-ASCENDER-CONTROL-PLANE-OBJECTS-004
- **Command**: molecule test -s default
- **Pass**: Molecule exits 0; the verify step asserts against the (stub) Ascender API that the template targets `create_rocky_vm.yml`, carries the two credentials, has `allow_simultaneous` false and the survey enabled, and its survey spec contains the six questions exactly as listed — the integer minimums no lower than the role's validation lower bounds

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

### Requirement: WebUI update job template
The entry point SHALL create a job template named `update_webui_podman` of job type `run` in organization `20031`, project `rel_labs`, inventory `20031 Inventory`, targeting playbook `update_webui_podman.yml` with the `ascender_machine_key` credential and `extra_vars` pinning `ansible_user: root` — the served container lives in root's podman store, not the credential user's — disallowing simultaneous runs, and asking for the job type on launch.

#### Scenario: Fresh run creates the WebUI update job template
- **GIVEN** the `update_webui_podman` job template does not exist
- **WHEN** the playbook is run via the `ascender_as_code.yml` entry point
- **THEN** the template exists with job type `run`, organization 20031, project `rel_labs`, inventory `20031 Inventory`, playbook `update_webui_podman.yml`, the single credential `ascender_machine_key`, `extra_vars` pinning `ansible_user: root`, `allow_simultaneous` false, and `ask_job_type_on_launch` true
- **ID**: T-ASCENDER-CONTROL-PLANE-OBJECTS-007
- **File**: molecule/default/verify.yml::T-ASCENDER-CONTROL-PLANE-OBJECTS-007
- **Command**: molecule test -s default
- **Pass**: Molecule exits 0; the verify step asserts against the (stub) Ascender API that the template exists with job type `run`, organization 20031, project `rel_labs`, inventory `20031 Inventory`, playbook `update_webui_podman.yml`, credentials exactly `ascender_machine_key`, `extra_vars` pinning `ansible_user: root`, `allow_simultaneous` false, and `ask_job_type_on_launch` true

#### Scenario: WebUI update job template re-run reports no change
- **GIVEN** the `update_webui_podman` job template already exists with the configured fields
- **WHEN** the playbook is run again via the `ascender_as_code.yml` entry point
- **THEN** the job template task reports no change and the scenario's idempotence step passes with zero changed tasks
- **ID**: T-ASCENDER-CONTROL-PLANE-OBJECTS-008
- **File**: molecule/default/molecule.yml::idempotence
- **Command**: molecule test -s default
- **Pass**: Molecule exits 0 and its built-in idempotence step re-runs converge against the still-running stub with zero tasks reporting changed, including the `update_webui_podman` job template task
