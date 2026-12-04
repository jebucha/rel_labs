# AGENTS.md

Guidance for AI coding agents working in this repository.

## Test commands (Molecule)

This section covers the Molecule scenarios under `molecule/`: the
root-level Ascender control-plane playbooks (`ascender_as_code.yml`,
`build_inventory.yml`), the `libvirt_vm` role (the `create_rocky10_vm`
job template's target), the `rust_server` role (the `update_rust_server`
job template's target), and the `update_webui_podman.yml` playbook (the
`update_webui_podman` job template's target). The other sections in this
file describe a different stack.

Five scenarios run entirely locally:

```sh
molecule test -s default      # stub-backed — bootstrap, idempotence re-run, control-plane contract (~1 min)
molecule test -s exhaust      # stub-backed — never-visible source, exact failure contract (~2 min)
molecule test -s vm-contract  # stub-less — the role's input-validation contracts, seconds
molecule test -s rust-update  # stub-less — the role's update contracts vs a stubbed rustserver CLI, seconds
molecule test -s webui-update # stub-less — the webui playbook's recreate + honest-failure contracts vs a stubbed containers.podman collection, seconds
```

(Plain `molecule test` runs only the `default` scenario — Molecule's
`--scenario-name` default.) The stub-backed scenarios start and stop
`molecule/stub_ascender.py` (a small fake Ascender API on port 18071)
themselves; its `MOLECULE_STUB_*` environment variables drive the
additional matrix variants. `vm-contract` runs the `libvirt_vm` role's
validation failure contracts against `localhost` with no API and no
libvirt (every validation precedes the role's first libvirt call).
`rust-update` runs the `rust_server` role's update contracts — detection,
conditional apply, summary, and the mods-update tail — against `localhost`
with no API and no real server (the `rustserver` CLI is replaced by a
scenario-local stub). `webui-update` runs the `update_webui_podman.yml`
playbook's recreate sequence and honest-failure contracts against
`localhost` with no API, no podman, and no real host (the
`containers.podman` collection is replaced by a scenario-local stub).

Molecule is pinned at 26.11.0 and installed with
`uv tool install --python 3.13 "molecule==26.11.0" --with "ansible-core==2.19.11"`
(same ansible-core as the repo's `ansible-playbook`); setup details are
in `README.md` → Development.

`molecule test -s live` is **destructive**: it deletes and re-bootstraps
the 20031 objects on the lab Ascender. `molecule test -s vm-live` is
equally lab-touching: it creates and destroys the lab VMs `vm-live-a`
and `vm-live-b` (plus a transient `vm-live-orphan` overlay file), roughly
10–20 minutes. Only run either when intentionally testing against the
lab — `live`'s `prepare` fails early unless `CONTROLLER_HOST` is in the
allowlist in `molecule/live/prepare.yml` and live credentials
(`CONTROLLER_OAUTH_TOKEN` or
`CONTROLLER_USERNAME`/`CONTROLLER_PASSWORD`) are exported, and `vm-live`'s
shared gate play (`molecule/vm-live/gate.yml`) fails early unless
`VM_LIVE_HOST` is in its allowlist and `VM_LIVE_PUBKEY_FILE` plus
`VM_LIVE_SSH_KEY` both exist (the private key outside the working tree).
The untracked `.env` file holds the live credentials — never commit it.

## Python environment: always use uv

This project's tooling was migrated to [uv](https://docs.astral.sh/uv/) (>= 0.13) and
`uv.lock` is the source of truth for the environment.

- **Run everything through `uv run`** — never activate `.venv` directly
  (no `source .venv/bin/activate`), never call the venv's binaries directly
  (`.venv/bin/python`, `.venv/bin/pytest`), and never use system `python`/`python3`,
  `pip`, or `venv`.
- Sync the environment with `uv sync` before running anything if the lockfile or
  `pyproject.toml` changed (or when in doubt).
- Add or pin dependencies with `uv add` — never edit `pyproject.toml` by hand and
  never `pip install` into the environment. Library pins must stay exact (see the
  runbook in `README.md` for the fetcher-update procedure).

Canonical commands (see `README.md` → Development):

```sh
uv sync                                                # create/sync the local environment
uv run python -m pytest tests/ -q --ignore=tests/e2e   # unit + API + logging tests
uv run python -m playwright install chromium           # one-time, for e2e
uv run python -m pytest tests/e2e/ -q                  # e2e UI tests (headless Chromium)
uv run python -m app.main                              # run locally, http://localhost:8000
```

Note: the project's declared test commands (e.g. in OpenSpec Test Requirement
blocks) are written as `python -m pytest …`; execute them through `uv run`
(i.e. `uv run python -m pytest …`) so they run in the locked uv environment.

## OpenSpec workflow

Feature work follows the OpenSpec change workflow (see `openspec/`):
`/opsx-propose` → `/opsx-apply` → `/opsx-validate` (fresh session, a model that
did not write the code) → `/opsx-archive`. Validation reports live under
`openspec/changes/<name>/validations/`.

Before archiving, bump the app's minor version for any change that ships
user-visible changes: run `uv version --bump minor` (never hand-edit
`pyproject.toml`). Under 0.x versioning, breaking changes also take a minor
bump.

## Conventions

- Vanilla JS UI with no build step, no framework, no CDN; all fetched content
  enters the DOM via `textContent` only (never `innerHTML`).
- No blocking I/O on the event loop — filesystem work goes through
  `asyncio.to_thread`.
- The single-flight semaphore governs only the YouTube fetch chain; read
  endpoints must not touch it.
