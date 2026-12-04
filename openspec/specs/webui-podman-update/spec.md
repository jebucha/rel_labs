# webui-podman-update Specification

## Purpose

Defines how `update_webui_podman.yml` recreates the `open-webui` container from the latest image on the `webui` inventory group, including which not-found conditions are tolerated and which failures must fail the play.

## Requirements

### Requirement: Container recreation sequence
The playbook SHALL target the `webui` inventory group with privilege escalation and, on each target host, in order: remove the `open-webui` container (the collection's default force delete, which also stops a running one), remove the local `ghcr.io/open-webui/open-webui` image, pull the latest image, and start a new `open-webui` container from it with the named volume `open-webui` mounted at `/app/backend/data`, `restart_policy: always`, and `network_mode: host`.

#### Scenario: Steady-state recreate runs the full sequence
- **GIVEN** the stubbed podman reports an existing running `open-webui` container and a locally present image
- **WHEN** the playbook runs
- **THEN** the stub journal shows, in order: container remove, image remove, image pull, container start, and the start carries the `open-webui:/app/backend/data` volume, `restart_policy=always`, and host network mode
- **ID**: T-WEBUI-PODMAN-UPDATE-001
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-001
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0 and the verify step asserts the stub journal's operation order and the start operation's volume, restart policy, and network mode

#### Scenario: Missing container and image are tolerated
- **GIVEN** the stubbed podman reports no `open-webui` container and no local image, so the remove operations report not-found
- **WHEN** the playbook runs
- **THEN** the play completes successfully through the pull and start, and those not-found operations do not fail the run
- **ID**: T-WEBUI-PODMAN-UPDATE-002
- **File**: molecule/webui-update/verify.yml::T-WEBUI-PODMAN-UPDATE-002
- **Command**: molecule test -s webui-update
- **Pass**: Molecule exits 0 and the verify step asserts the converge run succeeded despite the not-found remove responses and the journal shows pull and start still executed

### Requirement: Honest failure reporting
The playbook SHALL NOT use play-level `ignore_errors`. Failures after the tolerated not-found cases — image pull and container start — SHALL fail the play so the job result reflects reality.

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