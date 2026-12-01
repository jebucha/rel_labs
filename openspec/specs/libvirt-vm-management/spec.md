# libvirt-vm-management Specification

## Purpose

Defines the behavior of the `libvirt_vm` role when managing lab VMs from the Rocky 10 template — input normalization and validation, VM creation with cloud-init users, autostart, and IP discovery, and VM destruction — as driven by the `create_rocky10_vm` Ascender job template or direct extra vars.

## Requirements

### Requirement: Input validation before libvirt interaction
The role SHALL normalize the state input (trim, lowercase, unwrap a one-item list) and reject invalid inputs with a descriptive failure that names the received value, before issuing any libvirt command. The validation tasks SHALL run on any Ansible target without a libvirt connection.

#### Scenario: Invalid state value
- **GIVEN** `libvirt_vm_state` is set to a value other than `present` or `absent`
- **WHEN** the role runs
- **THEN** the run fails before any libvirt command with a message naming the allowed values and the received value with its type
- **ID**: T-LIBVIRT-VM-MANAGEMENT-001
- **File**: molecule/vm-contract/verify.yml::T-LIBVIRT-VM-MANAGEMENT-001
- **Command**: molecule test -s vm-contract
- **Pass**: Molecule exits 0 (the expected role failure is captured by the scenario, not propagated); verify asserts the captured failure names `'present' or 'absent'` and the received value, and that no libvirt command was issued

#### Scenario: Invalid VM name
- **GIVEN** `libvirt_vm_name` is set to a value that does not match `^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$`
- **WHEN** the role runs
- **THEN** the run fails before any libvirt command with a message naming the pattern and the received value
- **ID**: T-LIBVIRT-VM-MANAGEMENT-002
- **File**: molecule/vm-contract/verify.yml::T-LIBVIRT-VM-MANAGEMENT-002
- **Command**: molecule test -s vm-contract
- **Pass**: Molecule exits 0; verify asserts the captured failure names the name pattern and the received value

#### Scenario: User with a non-OpenSSH key
- **GIVEN** a user entry whose `ssh_authorized_keys` contains a line that is not an OpenSSH public key
- **WHEN** the role runs with `libvirt_vm_state: present`
- **THEN** the run fails before any libvirt command with a message naming the user and the OpenSSH public key requirement
- **ID**: T-LIBVIRT-VM-MANAGEMENT-003
- **File**: molecule/vm-contract/verify.yml::T-LIBVIRT-VM-MANAGEMENT-003
- **Command**: molecule test -s vm-contract
- **Pass**: Molecule exits 0; verify asserts the captured failure names the user and the key requirement

#### Scenario: Disallowed bridge
- **GIVEN** `libvirt_vm_bridge` is set to a bridge outside the allowed list
- **WHEN** the role runs with `libvirt_vm_state: present`
- **THEN** the run fails before any libvirt command with a message naming the allowed bridges and the received value
- **ID**: T-LIBVIRT-VM-MANAGEMENT-004
- **File**: molecule/vm-contract/verify.yml::T-LIBVIRT-VM-MANAGEMENT-004
- **Command**: molecule test -s vm-contract
- **Pass**: Molecule exits 0; verify asserts the captured failure names the allowed bridges and the received value

#### Scenario: Disk path equal to the template
- **GIVEN** `libvirt_vm_disk_path` equals `libvirt_vm_template`
- **WHEN** the role runs
- **THEN** the run fails before any libvirt command with a message protecting the template image
- **ID**: T-LIBVIRT-VM-MANAGEMENT-005
- **File**: molecule/vm-contract/verify.yml::T-LIBVIRT-VM-MANAGEMENT-005
- **Command**: molecule test -s vm-contract
- **Pass**: Molecule exits 0; verify asserts the captured failure names the disk path and the template image

#### Scenario: Missing public key
- **GIVEN** `libvirt_vm_state` is `present`, no `libvirt_vm_users_yaml` override is supplied, and the `public_key` extra var is not defined
- **WHEN** the role runs
- **THEN** the run fails before any libvirt command with a message pointing at the SSH key credential that injects `public_key`
- **ID**: T-LIBVIRT-VM-MANAGEMENT-006
- **File**: molecule/vm-contract/verify.yml::T-LIBVIRT-VM-MANAGEMENT-006
- **Command**: molecule test -s vm-contract
- **Pass**: Molecule exits 0; verify asserts the captured failure names `public_key` and the credential

#### Scenario: Survey-style state is normalized
- **GIVEN** `libvirt_vm_state` arrives capitalized or padded, as Ascender survey answers can
- **WHEN** the role runs on the lab VM host
- **THEN** the state is treated as its normalized value and the VM is created
- **ID**: T-LIBVIRT-VM-MANAGEMENT-007
- **File**: molecule/vm-live/verify.yml::T-LIBVIRT-VM-MANAGEMENT-007
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; converge created `vm-live-a` with `libvirt_vm_state: "Present"` and verify asserts the domain exists under the normalized lowercase name and is running — the creation assertions themselves ride the same run and are specified by T-LIBVIRT-VM-MANAGEMENT-008 — so a run that failed state validation would have failed converge

### Requirement: Creation from template
For `present` with no existing VM of the given name, the role SHALL define and start a VM from the template image with a qcow2 thin overlay at the configured disk path, the requested memory and vcpus, the selected bridge or network with a virtio model, a virtio-serial guest-agent channel, and a cloud-init drive creating the configured users. The template SHALL be used read-only, and an existing overlay disk without a domain SHALL abort the run.

#### Scenario: Fresh creation on the lab host
- **GIVEN** the template image exists on the lab VM host, the host bridge exists, and no VM with the test name exists
- **WHEN** the role runs with `libvirt_vm_state: present` and the default sizing
- **THEN** the domain exists and is running, the overlay disk exists at the configured path, the configured user is present with password authentication disabled, and SSH with the injected key succeeds
- **ID**: T-LIBVIRT-VM-MANAGEMENT-008
- **File**: molecule/vm-live/verify.yml::T-LIBVIRT-VM-MANAGEMENT-008
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; verify asserts against the lab VM host that the domain is running, the overlay disk exists, the user entry and its key are present, the guest's sshd rejects password authentication and root login (`ssh_pwauth: false`, `disable_root: true` in the cloud-init config), and an SSH login with the private half of the injected key pair succeeds

#### Scenario: Creation fails when the VM already exists
- **GIVEN** a VM with the name exists
- **WHEN** the role runs with `libvirt_vm_state: present` and the default fail-if-exists behavior
- **THEN** the run fails with a message naming the VM and the host
- **ID**: T-LIBVIRT-VM-MANAGEMENT-009
- **File**: molecule/vm-live/verify.yml::T-LIBVIRT-VM-MANAGEMENT-009
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; converge re-ran the role against the existing VM inside a captured block, and verify asserts the captured failure names the VM — the second run must fail, not re-create

#### Scenario: Overlay disk without a domain aborts creation
- **GIVEN** the configured disk path holds an overlay file and no VM with that name is defined
- **WHEN** the role runs with `libvirt_vm_state: present`
- **THEN** the run fails before defining the VM with a message naming the disk path and the VM
- **ID**: T-LIBVIRT-VM-MANAGEMENT-015
- **File**: molecule/vm-live/verify.yml::T-LIBVIRT-VM-MANAGEMENT-015
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; converge wrote the orphan file and captured the role failure, and verify asserts the captured message names the disk path and `vm-live-orphan` and that no domain by that name is defined

#### Scenario: Autostart is on by default
- **GIVEN** the autostart variable is left at its default
- **WHEN** the role creates a VM
- **THEN** the domain's autostart is enabled
- **ID**: T-LIBVIRT-VM-MANAGEMENT-010
- **File**: molecule/vm-live/verify.yml::T-LIBVIRT-VM-MANAGEMENT-010
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; verify asserts the default-created domain reports autostart enabled on the lab VM host

#### Scenario: Autostart is honored when disabled
- **GIVEN** the autostart variable is explicitly set to false
- **WHEN** the role creates a VM
- **THEN** the domain's autostart is disabled
- **ID**: T-LIBVIRT-VM-MANAGEMENT-011
- **File**: molecule/vm-live/verify.yml::T-LIBVIRT-VM-MANAGEMENT-011
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; verify asserts the explicitly-disabled domain reports autostart off on the lab VM host

### Requirement: IP discovery and SSH readiness
After creation, the role SHALL discover the VM's IPv4 address (guest agent on bridges, libvirt lease on NAT networks), wait for SSH on that address, and report the VM name and IP; if no address is reported within the retry budget, the run SHALL fail with a message naming the discovery source and the elapsed budget.

#### Scenario: IP discovered and SSH answers
- **GIVEN** a VM was just created on a bridged interface
- **WHEN** the role continues after creation
- **THEN** an IPv4 address is discovered, SSH answers on that address, and the run reports the VM name and IP
- **ID**: T-LIBVIRT-VM-MANAGEMENT-012
- **File**: molecule/vm-live/verify.yml::T-LIBVIRT-VM-MANAGEMENT-012
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; verify asserts the reported IP is a non-loopback address reachable on port 22 with an OpenSSH banner, matching the address the role discovered

#### Scenario: No address within the retry budget fails
- **GIVEN** a VM was just created and its guest agent reports no address within the configured retry budget
- **WHEN** the role waits for the IPv4 address
- **THEN** the run fails with a message naming the discovery source and the elapsed budget
- **ID**: T-LIBVIRT-VM-MANAGEMENT-016
- **File**: molecule/vm-live/verify.yml::T-LIBVIRT-VM-MANAGEMENT-016
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; converge created `vm-live-b` with `libvirt_vm_ip_retries: 1` and `libvirt_vm_ip_delay: 1` inside a captured block, and verify asserts the captured message names `agent` and the `1s` elapsed budget, and that `vm-live-b` exists with autostart disabled

### Requirement: Destruction
For `absent`, the role SHALL power off the VM if it is running, undefine it, and delete its overlay disk; the template SHALL not be touched; and destroying a name that does not exist SHALL succeed as a no-op.

#### Scenario: Running VM destroyed
- **GIVEN** a VM with the test name exists and is running
- **WHEN** the role runs with `libvirt_vm_state: absent`
- **THEN** the domain is undefined, the overlay disk is removed, and the template image is untouched
- **ID**: T-LIBVIRT-VM-MANAGEMENT-013
- **File**: molecule/vm-live/cleanup.yml::T-LIBVIRT-VM-MANAGEMENT-013
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; after the cleanup's destroy run, verify against the lab VM host that the domain is undefined, the overlay disk is gone, and the template image still exists with its size unchanged

#### Scenario: Destroying a missing VM is a no-op
- **GIVEN** no VM with the name exists
- **WHEN** the role runs with `libvirt_vm_state: absent`
- **THEN** the run succeeds with no failure
- **ID**: T-LIBVIRT-VM-MANAGEMENT-014
- **File**: molecule/vm-live/cleanup.yml::T-LIBVIRT-VM-MANAGEMENT-014
- **Command**: molecule test -s vm-live
- **Pass**: Molecule exits 0; cleanup ran the destroy a second time against the already-absent name and that run succeeded with no failed task — idempotent absence
