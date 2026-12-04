# rel_labs

Ansible playbooks for the lab's Ascender control plane and the lab VMs it
manages: the `20031` inventory and its `20031-source` inventory source (an
SCM-backed sync of this repo), the `ssh_keys` custom credential type, the
`deploy_prometheus_server`, `create_rocky10_vm`, `update_rust_server`, and
`update_webui_podman` job templates, the `libvirt_vm` role that creates and
destroys Rocky 10 VMs from the lab's template image, and the `rust_server`
role that checks the lab's Rust dedicated server for updates and applies
them when available.

## Layout

- `ascender_as_code.yml` — the entry point (also the playbook the `rel_labs`
  project syncs for its job templates). Builds, in order: the inventory
  chain, the credentials, and the four job templates.
- `build_inventory.yml` — the inventory bootstrap it includes: the `20031
  Inventory` inventory, the `20031-source` source, the triggered update
  job, and the shared visibility waits.
- `custom_credentials.yml` — the `ssh_keys` custom credential type
  (`kind: cloud`; fields `pubkey`/`privkey`/`privkeypass` secret,
  `keypair_name` not) with its extra-vars injectors (`public_key`,
  `private_key`, `privkey_pass`, `keypair_label`).
- `create_rocky_vm.yml` — the `create_rocky10_vm` job template's target:
  runs the `libvirt_vm` role on the `vm_hosts` group (`present` creates a
  VM from the template, `absent` destroys it and removes its overlay disk).
- `deploy_prometheus.yml` — the `deploy_prometheus_server` job template's
  target: deploys the Prometheus stack to the `prometheus` group.
- `rust_update.yml` — the `update_rust_server` job template's target: runs
  the `rust_server` role on `rust.jebucha.com` (checks for a Rust server
  update with the `rustserver` CLI, applies it when available, and then
  updates the installed mods with the CLI's `mu` subcommand).
- `update_webui_podman.yml` — the `update_webui_podman` job template's
  target: recreates the Open-WebUI podman container on the `webui` group's
  host — removes the old container (force-deleted, which also stops a
  running one) and image, pulls the latest image, and starts a fresh
  container.
- `roles/` — `libvirt_vm` (input validation, thin-overlay creation from the
  template, cloud-init users, autostart, IP discovery, destruction),
  `rust_server` (Rust server update detection, conditional apply, and the
  mods update that follows each apply, via the `rustserver` CLI), plus the
  vendored monitoring roles (`prometheus`, `node_exporter`,
  `blackbox_exporter`).
- `inventory/hosts.yml` — the static inventory: `rocky` (the lab hosts,
  including `beast.johnbuchanan.net`), `vm_hosts` (the VM host),
  `prometheus`, `debian`, and `ubuntu` groups.
- `tasks/wait_visible.yml` — the shared visibility wait the bootstrap
  chains poll (30 attempts, 2 s delay).
- `collections/` — `requirements.yml` (the only tracked file) plus
  `ansible_collections/`, the install artifact the playbooks and scenarios
  resolve from.
- `molecule/` — the test scenarios, plus `stub_ascender.py` (a small fake
  of the Ascender API on port 18071 that the stub-backed scenarios start
  and stop themselves).

## Development

### Setup

Install the collections the playbooks and scenarios resolve from (only
`collections/requirements.yml` is tracked — `ansible_collections/` is an
install artifact):

```sh
ansible-galaxy collection install -r collections/requirements.yml
```

### Environment

- `ansible-core` 2.19.x — the playbooks run through the system
  `ansible-playbook` (`/usr/bin/ansible-playbook`, core 2.19.11);
  `ansible.cfg` supplies the inventory and collection paths.
- Molecule 26.11.0 for the scenario tests. Pin it exactly and install it
  in a uv tool environment pinned to the same ansible-core, so the
  scenarios exercise the playbooks under the same engine:

  ```sh
  uv tool install --python 3.13 "molecule==26.11.0" --with "ansible-core==2.19.11"
  ```

  `molecule --version` should then print
  `molecule 26.11.0 using python 3.13` with `ansible: 2.19.11`.

### The `create_rocky10_vm` survey

The VM job template is survey-driven: its `Create Rocky VM Vars` survey
collects the role's inputs as extra vars —

| Question | Variable | Type | Bounds / choices | Default |
|----------|----------|------|------------------|---------|
| VM Name | `libvirt_vm_name` | text | — | — |
| VM State | `libvirt_vm_state` | multiplechoice | `present` / `absent` | `present` |
| VM Memory | `libvirt_vm_memory_mb` | integer | 1024–65536 | 2048 |
| Vcpu Count | `libvirt_vm_vcpus` | integer | 1–16 | 2 |
| Disk Size | `libvirt_vm_disk_gb` | integer | 20–500 | 30 |
| VM Bridge | `libvirt_vm_bridge` | multiplechoice | `bridge0` / `bridge1` | `bridge0` |

The role validates every input (naming the allowed values and the received
value) before issuing any libvirt command, and `allow_simultaneous` is
false so only one VM job runs at a time.

### Tests (Molecule scenarios)

The scenarios live under `molecule/`. Five run entirely locally and fast:

| Scenario | Command | What it does | Rough runtime |
|----------|---------|--------------|---------------|
| `default` | `molecule test -s default` | Full bootstrap against the stub Ascender, a steady-state re-run (the idempotence step), and verify asserting the whole control-plane contract (inventory chain, credential type, all four job templates, the survey) | ~1 minute |
| `exhaust` | `molecule test -s exhaust` | The source never becomes visible — the visibility wait's exact failure contract | ~2 minutes |
| `vm-contract` | `molecule test -s vm-contract` | The `libvirt_vm` role's six input-validation failure contracts, run against `localhost` — no stub, no API, no libvirt (the validations all precede the role's first libvirt call) | seconds |
| `rust-update` | `molecule test -s rust-update` | The `rust_server` role's update-detection / conditional-apply / summary / mods-update contracts, run against `localhost` with a stubbed `rustserver` binary — no stub API, no real server | seconds |
| `webui-update` | `molecule test -s webui-update` | The `update_webui_podman.yml` playbook's recreate sequence and honest-failure contracts (image-pull and container-start failures), run against `localhost` with a stubbed `containers.podman` collection — no stub API, no podman, no real host | seconds |

The `default` and `exhaust` scenarios are stub-backed: `prepare` starts
`molecule/stub_ascender.py` on port 18071 and `cleanup` stops it. The
stub's state knobs drive additional matrix variants (seeded list views,
delayed visibility, never-visible source); see `molecule/stub_ascender.py`
for the `MOLECULE_STUB_*` environment variables.

(Plain `molecule test` runs only the `default` scenario — Molecule's
`--scenario-name` default; pass `-s <name>` to target a specific one.)

### The gated lab scenarios

Two scenarios touch the lab and are run only when intentionally testing
against it:

- `molecule test -s live` (a few minutes) is destructive for the control
  plane: its `prepare` deletes the bootstrapped objects (inventory,
  source, job template) on the real lab Ascender and `converge`
  re-bootstraps them from scratch. `prepare` refuses to run unless
  `CONTROLLER_HOST` names one of the lab hosts allowlisted in
  `molecule/live/prepare.yml` and live credentials are exported:

  ```sh
  export CONTROLLER_HOST="http://ascender.jebucha.com"
  export CONTROLLER_OAUTH_TOKEN="..."   # or CONTROLLER_USERNAME / CONTROLLER_PASSWORD
  molecule test -s live
  ```

  The local `.env` file holds the live credentials; it is untracked —
  never commit it.

- `molecule test -s vm-live` (roughly 10–20 minutes) creates and destroys
  the lab VMs `vm-live-a` and `vm-live-b` (plus a transient
  `vm-live-orphan` overlay file) on the VM host, exercising the role's
  create / IP / autostart / destroy contracts and its already-exists,
  orphaned-overlay, and IP-timeout failures. Its shared gate play
  (`molecule/vm-live/gate.yml`) fails early with a named reason unless:

  ```sh
  export VM_LIVE_HOST="beast.johnbuchanan.net"   # allowlisted in gate.yml
  export VM_LIVE_PUBKEY_FILE="$HOME/.ssh/id_ed25519.pub"
  export VM_LIVE_SSH_KEY="$HOME/.ssh/id_ed25519"
  molecule test -s vm-live
  ```

  `VM_LIVE_PUBKEY_FILE` is the public key the role injects into the VMs
  (base64-encoded, as the `ssh_keys` credential does) and `VM_LIVE_SSH_KEY`
  is its private half, used only for the guest SSH-login asserts. The
  private key must live outside the working tree — the same
  keep-secrets-out-of-the-repo convention as `.env`.

### Recovering a stranded VM

If a VM run ever stops mid-create (for example, an SSH drop), the
`vm-live` scenario's cleanup — or a manual equivalent on the VM host —
restores the clean state:

```sh
# run the create_rocky10_vm job template with VM State = absent
# (extra var libvirt_vm_state=absent), or directly on the VM host:
sudo virsh -c qemu:///system destroy <vm-name>   # only if still running
sudo virsh -c qemu:///system undefine <vm-name>
sudo rm /vmstore/vms/<vm-name>.qcow2             # the overlay disk; the template is never touched
```
