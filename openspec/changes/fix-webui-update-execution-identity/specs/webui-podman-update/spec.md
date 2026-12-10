# Spec Delta

## MODIFIED Requirements

### Requirement: Container recreation sequence
The playbook SHALL target the `webui` inventory group as root (pinned via `ansible_user: root` at play and template level; Ascender ignores `become`) and, on each target host, in order: remove the `open-webui` container (force delete stops a running one), remove the local `ghcr.io/open-webui/open-webui` image, pull the latest image, start it with the named volume `open-webui` at `/app/backend/data`, `restart_policy: always`, `network_mode: host`, then verify per "Post-run serving verification".

#### Scenario: Steady-state recreate runs the full sequence
- **GIVEN** the stubbed podman reports an existing running `open-webui` container and a locally present image
- **WHEN** the playbook runs
- **THEN** the stub journal shows, in order: container remove, image remove, image pull, container start, container info — and the start carries the `open-webui:/app/backend/data` volume, `restart_policy=always`, and host network mode
- **ID**: T-WEBUI-PODMAN-UPDATE-001
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-001
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0 and the verify step asserts the stub journal's five-operation order, the start operation's volume, restart policy, and network mode, and the container info call's target name

#### Scenario: Missing container and image are tolerated
- **GIVEN** the stubbed podman reports no `open-webui` container and no local image, so the remove operations report not-found
- **WHEN** the playbook runs
- **THEN** the play completes successfully through the pull, the start, and the post-run verification, and those not-found operations do not fail the run
- **ID**: T-WEBUI-PODMAN-UPDATE-002
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-002
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0 and the verify step asserts the converge run succeeded despite the not-found remove responses and the journal shows pull, start, and info still executed

## ADDED Requirements

### Requirement: Post-run serving verification
After the container start, the playbook SHALL verify that the `open-webui` container in the podman store the play is connected to exists, is running, and runs the image the play just pulled; a verification failure SHALL fail the play, so a job that left the served container missing, stopped, or stale reports failed instead of successful.

#### Scenario: Steady-state run verifies the running container
- **GIVEN** the stubbed podman reports an existing running `open-webui` container and a locally present image
- **WHEN** the playbook runs
- **THEN** the journal shows a container info call after the container start, naming `open-webui`, and the play completes successfully with the verification passing
- **ID**: T-WEBUI-PODMAN-UPDATE-005
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-005
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0 and the verify step asserts the steady-state case's journal places the container info operation last, after the start, with `open-webui` as its target

#### Scenario: Verification failure fails the play
- **GIVEN** the stubbed podman is told the `open-webui` container it reports is not running the pulled image — the crash-looped shadow state the December 2026 defect produced
- **WHEN** the playbook runs
- **THEN** the run fails at the verification task and the failure names the mismatch — the container start's success alone does not carry the job
- **ID**: T-WEBUI-PODMAN-UPDATE-006
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-006
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0; the verify step's failure-contract run shows the converge play failed at the verification task, reported the stub's injected not-running state there, and the journal shows the info operation as the last one
