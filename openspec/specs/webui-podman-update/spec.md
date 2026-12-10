# webui-podman-update Specification

## Purpose

Defines how `update_webui_podman.yml` recreates the `open-webui` container from the latest image on the `webui` inventory group, including which not-found conditions are tolerated and which failures must fail the play.

## Requirements

### Requirement: Container recreation sequence
The playbook SHALL target the `webui` inventory group as root (pinned via `ansible_user: root` at play and template level; Ascender ignores `become`) and, on each target host, in order: remove the `open-webui` container (force delete stops a running one), remove the local `ghcr.io/open-webui/open-webui` image, pull the latest image, start it with the named volume `open-webui` at `/app/backend/data`, `restart_policy: always`, `network_mode: host`, then verify per "Post-run serving verification".

#### Scenario: Steady-state recreate runs the full sequence
- **GIVEN** the stubbed podman reports an existing running `open-webui` container and a locally present image
- **WHEN** the playbook runs
- **THEN** the stub journal shows, in order: container remove, image remove, image pull, container start, container info — and the start carries the `open-webui:/app/backend/data` volume, `restart_policy=always`, and host network mode
- **ID**: T-WEBUI-PODMAN-UPDATE-001
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-001
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0 and the verify step asserts the stub journal's five-operation order and the start operation's volume, restart policy, and network mode (the container info call's target name and last position are asserted by T-WEBUI-PODMAN-UPDATE-005)

#### Scenario: Missing container and image are tolerated
- **GIVEN** the stubbed podman reports no `open-webui` container and no local image, so the remove operations report not-found
- **WHEN** the playbook runs
- **THEN** the play completes successfully through the pull, the start, and the post-run verification, and those not-found operations do not fail the run
- **ID**: T-WEBUI-PODMAN-UPDATE-002
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-002
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0 and the verify step asserts the converge run succeeded despite the not-found remove responses and the journal shows pull, start, and info still executed

### Requirement: Honest failure reporting
The playbook SHALL NOT use play-level `ignore_errors`. Failures after the tolerated not-found cases — image pull, container start, and post-run verification — SHALL fail the play so the job result reflects reality.

#### Scenario: Image pull failure fails the play
- **GIVEN** the stubbed podman is told to fail the image pull
- **WHEN** the playbook runs
- **THEN** the run fails at the pull task and the container start does not execute
- **ID**: T-WEBUI-PODMAN-UPDATE-003
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-003
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0; the verify step's failure-contract run shows the converge play failed on the pull task and the journal shows no container start after the failed pull

#### Scenario: Container start failure fails the play
- **GIVEN** the stubbed podman is told to fail the container start
- **WHEN** the playbook runs
- **THEN** the run fails at the start task
- **ID**: T-WEBUI-PODMAN-UPDATE-004
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-004
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0; the verify step's failure-contract run shows the converge play failed on the container start task

### Requirement: Post-run serving verification
After the container start, the playbook SHALL verify that the `open-webui` container in the podman store the play is connected to exists, is running, and runs the image the play just pulled; a verification failure SHALL fail the play, so a job that left the served container missing, stopped, or stale reports failed instead of successful.

#### Scenario: Steady-state run verifies the running container
- **GIVEN** the stubbed podman reports an existing running `open-webui` container and a locally present image
- **WHEN** the playbook runs
- **THEN** the journal shows a container info call after the container start, naming `open-webui`, and the play completes successfully with the verification passing
- **ID**: T-WEBUI-PODMAN-UPDATE-005
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-005
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0 and the verify step asserts the steady-state case's journal places the container info operation last, after the start, with its target name the list `['open-webui']` (the module's `name` argument is a list; the stub journals it as such)

#### Scenario: Verification failure fails the play
- **GIVEN** the stubbed podman is told the `open-webui` container it reports is not running (`State.Running` false) — the crash-looped shadow state the December 2026 defect produced
- **WHEN** the playbook runs
- **THEN** the run fails at the verification task and the failure output carries the literal `post-run verification failed` prefix naming the running-state mismatch — the container start's success alone does not carry the job
- **ID**: T-WEBUI-PODMAN-UPDATE-006
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-006
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0; the verify step's failure-contract run shows the converge play failed at the verification task, the output contains `post-run verification failed` with the rendered not-running state (`State.Running=False`), and the journal shows the info operation as the last one

#### Scenario: Missing container at verification fails the play
- **GIVEN** the stubbed podman is told the container info call returns no container (`containers` empty) — the wrong-store state the December 2026 defect produced when the job connected to the wrong user's store
- **WHEN** the playbook runs
- **THEN** the run fails at the verification task and the failure output carries the literal `post-run verification failed` prefix naming the identity trap (the job may have connected to the wrong user's podman store)
- **ID**: T-WEBUI-PODMAN-UPDATE-007
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-007
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0; the verify step's failure-contract run shows the converge play failed at the verification task, the output contains `post-run verification failed` and `wrong user's podman store`, and the journal shows the info operation as the last one

#### Scenario: Stale image at verification fails the play
- **GIVEN** the stubbed podman is told the running `open-webui` container reports an `Image` ID different from the image the play just pulled
- **WHEN** the playbook runs
- **THEN** the run fails at the verification task and the failure output carries the literal `post-run verification failed` prefix naming the image mismatch
- **ID**: T-WEBUI-PODMAN-UPDATE-008
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-008
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0; the verify step's failure-contract run shows the converge play failed at the verification task, the output contains `post-run verification failed` with the rendered container `Image` and pulled `Id` values differing, and the journal shows the info operation as the last one