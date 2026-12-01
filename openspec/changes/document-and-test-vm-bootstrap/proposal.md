# Proposal

## Why

Since Nov 19 the repo gained functionality that both the README and the test
suite predate: the `ssh_keys` custom credential type, the
`create_rocky10_vm` job template (with survey), and the entire `libvirt_vm`
role. The result is a three-way drift:

- The stub-backed `molecule test -s default` scenario has been **red** since
  `ascender_as_code.yml` started including `custom_credentials.yml` — the stub
  has no `credential_types` endpoint, so converge fails.
- The `libvirt_vm` role and the new control-plane objects have **zero test
  coverage** — `molecule/default/verify.yml` only light-checks the
  `deploy_prometheus_server` job template's existence.
- `README.md` describes the pre-VM repo: it omits `custom_credentials.yml`,
  `create_rocky_vm.yml`, the `roles/` tree, the inventory groups, and the
  collection bootstrap step; the test matrix is documented only there and in
  `AGENTS.md`.

This change restores the local suite to green, gives every new behavior an
executable test contract, and brings the documentation in line with the repo.

## What Changes

- **Stub extension (layer 1, local):** `molecule/stub_ascender.py` gains a
  `credential_types` collection so the real entry point runs end-to-end
  against it; `molecule/default/verify.yml` asserts the `ssh_keys` credential
  type (fields, secret flags, extra-vars injectors) and both job templates
  (`deploy_prometheus_server`, `create_rocky10_vm` including survey spec,
  playbook target, and credential list). The `default` scenario (happy path +
  idempotence) goes green again.
- **Role validation contracts (layer 2, local, no libvirt required):** a new
  stub-less scenario runs the `libvirt_vm` role's validation paths against
  `localhost` with invalid inputs (bad state, bad name, invalid users,
  disallowed bridge, disk path equal to the template, missing `public_key`)
  and asserts the exact failure messages, using the same captured-failure
  pattern as the `exhaust` scenario. These paths fail before any libvirt
  call, so no hardware is needed.
- **Gated VM lifecycle scenario (layer 3, lab):** a new `molecule/vm-live`
  scenario, gated like `-s live` (lab-host allowlist + two exported key-file
  variables in a shared gate play), creates two throwaway VMs
  (`vm-live-a`, `vm-live-b`) on the lab VM host through the real role
  (template present, bridge up, no name collision checked in `prepare`),
  verifies power state, IP discovery, SSH, the cloud-init user, and
  autostart (on for A, off for B), captures the already-exists, orphaned
  overlay disk, and no-IPv4 timeout failures, and runs
  `libvirt_vm_state: absent` cleanup — including the idempotent no-op —
  even when verify fails.
- **Autostart baseline:** the working-tree fix — removal of the duplicate
  `autostart` key in `roles/libvirt_vm/tasks/main.yml` and
  `libvirt_vm_autostart: true` default in `defaults/main.yml` — is committed
  as the first implementation step; the spec pins autostart as
  variable-controlled with default on.
- **Documentation:** `README.md` rewritten to match the current repo (the
  five entry playbooks `ascender_as_code.yml`, `build_inventory.yml`,
  `custom_credentials.yml`, `create_rocky_vm.yml`, and
  `deploy_prometheus.yml`, the `libvirt_vm` role and vendored roles,
  inventory groups including `vm_hosts`, `ansible-galaxy collection install
  -r collections/requirements.yml` as the bootstrap step, and the full test
  matrix (three local scenarios — `default`, `exhaust`, `vm-contract` — and
  two gated ones — `live`, `vm-live`)); `AGENTS.md`
  test-commands section extended for the new scenarios; the stale
  "Placeholder" comment above `playbook: "deploy_prometheus.yml"` in
  `ascender_as_code.yml` corrected.
- **Repo hygiene:** untrack `roles/libvirt_vm/tasks/main.yml.bk` and
  `roles/libvirt_vm/defaults/main.yml.bk` (both currently tracked); add
  `*.bk` to `.gitignore`.

## Capabilities

### New Capabilities

- `ascender-control-plane-objects`: the control-plane objects
  `ascender_as_code.yml` bootstraps beyond the inventory chain — the
  `ssh_keys` custom credential type (fields and extra-vars injectors) and the
  `deploy_prometheus_server` and `create_rocky10_vm` job templates
  (playbook targets, credentials, and the VM survey contract) — plus the
  stub-backed verification of that state.
- `libvirt-vm-management`: the `libvirt_vm` role's behavior — input
  normalization and validation contracts, VM creation from the template
  (thin overlay, cloud-init users, autostart default on, IP discovery, SSH
  wait, detail publication), and VM destruction (power off, undefine, overlay
  disk removal, template untouched).

### Modified Capabilities

(none — `ascender-inventory-bootstrap`'s requirements are unchanged; the new
objects are adjacent to, not a modification of, the inventory chain)

## Impact

- **Code (test doubles + wrappers only):** `molecule/stub_ascender.py`,
  `molecule/default/verify.yml`, new `molecule/vm-contract/` (layer 2) and
  `molecule/vm-live/` (layer 3) scenario directories,
  `roles/libvirt_vm/{tasks,defaults}/main.yml` (autostart baseline, already in
  the working tree), `.gitignore`, the two tracked `.bk` backup files.
- **Docs:** `README.md`, `AGENTS.md`, one comment in `ascender_as_code.yml`.
- **No externally visible behavior change** beyond the autostart baseline
  (newly created VMs autostart, as the recent commits intended).
- **Lab impact:** `vm-live` creates and destroys two throwaway VMs
  (`vm-live-a`, `vm-live-b`) on the lab VM host; like `live`, it is gated
  behind an allowlist + key files and fails early otherwise. The plain
  `molecule test` matrix stays fully local.
- **No dependency changes** — `community.libvirt` is already pinned in
  `collections/requirements.yml`.
