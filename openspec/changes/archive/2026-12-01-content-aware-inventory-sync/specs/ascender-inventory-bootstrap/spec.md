# Spec Delta

## ADDED Requirements

### Requirement: Content changes to the referenced inventory file re-trigger the update
The playbook SHALL embed a content hash of the file the SCM inventory source points at (`inventory/hosts.yml`) in the source's `source_vars`, so that an edit to the file's content is visible to the inventory source task's comparison as a change to the source object and re-triggers the inventory source update. When the file content is unchanged, the embedded hash matches the stored value and the steady-state re-run keeps reporting zero changed tasks.

#### Scenario: Changed file content re-triggers the update
- **GIVEN** the inventory and the source exist and are queryable in Ascender, and the source's stored `hosts_hash` differs from the content hash of the current `inventory/hosts.yml`
- **WHEN** the playbook is run via the `ascender_as_code.yml` entry point
- **THEN** the inventory source task reports changed, the inventory source update task runs, the source's stored `hosts_hash` carries the current file's content hash, and a new update job record for the source exists with a non-failed status
- **ID**: T-ASCENDER-INVENTORY-BOOTSTRAP-009
- **File**: molecule/default/verify.yml::T-ASCENDER-INVENTORY-BOOTSTRAP-009
- **Command**: MOLECULE_STUB_SEED=stale-hash molecule test -s default
- **Pass**: Molecule exits 0 and the `default` scenario recap shows every action successful; the verify step asserts against the (stub) Ascender API that the source's `hosts_hash` equals the content hash of the checked-out `inventory/hosts.yml`, and that a new update job record for `20031-source` exists with a non-failed status
