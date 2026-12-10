# Proposal

## Why

The `update_webui_podman` Ascender job has reported "successful" since
2026-12-04 while the open-webui users actually hit stayed on v0.13.5: the
job SSHes as the machine credential's default user (`john`) and rebuilds a
**shadow** open-webui in john's rootless podman store, crash-looping on a
port conflict, while the container users actually reach — in **root's**
store, created manually and holding the real 1.2G data volume — is never
touched. Root cause is execution identity, not the playbook's logic: the
play's `become` keyword is ignored by Ascender, and the template's
`become_enabled` flag has no effect (verified on jobs 276, 326, 332). The
identity fix is landed and verified live (job 336 ran as uid 0 and updated
the root-store container to v0.14.0); what remains is to make the job
**fail loudly** if it ever reaches the wrong store or leaves the app not
serving again, and to correct the design history that masked the defect.

## What Changes

- **Execution identity fix (LANDED on main, verified live — commits 4c42188,
  8681eda, 70c42f8; live job 336):** `update_webui_podman.yml` pins
  `ansible_user: root` at play level and drops `become` entirely (combining
  `become` with an `ansible_user` override makes Ascender fall back to the
  credential's user — job 332); the `update_webui_podman` job template pins
  the same identity through `extra_vars` (codified in
  `ascender_as_code.yml`, asserted by the -007 contract). The controller key
  is authorized for root on beast. This change's specs bring the two affected
  requirement texts in line with the landed behavior.
- **Post-run serving verification (NEW):** after the container start, the
  playbook verifies the running `open-webui` container is running and runs
  the image the play just pulled; a mismatch fails the play, so "successful
  but not serving" — the exact failure that hid this defect for six days —
  can no longer happen silently.
- **Scenario contracts (NEW):** the `webui-update` stub gains a
  `podman_container_info` stub and a `WEBUI_STUB_FAIL_VERIFY` knob (modes
  `1`/`missing`/`stale` for the not-running, missing-container, and
  stale-image states); the steady-state journal assertions grow to the
  five-operation sequence; new fail-verify cases pin the new failure
  contracts (T-WEBUI-PODMAN-UPDATE-006 through -008), and the
  steady-state contract grows T-WEBUI-PODMAN-UPDATE-005.
- **Corrected design history (DOCUMENTATION):** the archived
  `2026-12-04-add-webui-podman-update` design's D2/D5 mechanism claims were
  wrong (the pull never failed; the "old form" never worked via Ascender —
  it was manual root runs). The correction is recorded in this change's
  design.md; the archive itself is left untouched, and the platform facts
  (become ignored, `become_enabled` ineffective, launch does not always sync
  the project first) are documented so future work does not re-derive them.
- **Shadow cleanup (DONE on the live host, 2026-12-10):** john's rootless
  shadow container, image (~4G), and app-generated volume (~1.1G) removed;
  the pre-existing `main`-tag image in john's store left alone (unrelated).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `webui-podman-update`: the "Container recreation sequence" requirement's
  privilege-escalation wording is replaced by the pinned-root identity (no
  `become`), its steady-state scenarios grow the post-start verification
  call, a new "Post-run serving verification" requirement (plus its
  failure contracts) is added, and the "Honest failure reporting"
  requirement gains post-run verification in its failure list.
- `ascender-control-plane-objects`: the "WebUI update job template"
  requirement gains the `extra_vars` identity pin (`ansible_user: root`) as
  a template field the entry point must create.

## Impact

- `update_webui_podman.yml` — verification task added (pull result
  registered); identity comments finalized (already landed).
- `ascender_as_code.yml`, `molecule/default/verify.yml` — `extra_vars` pin
  landed (70c42f8); this change's spec delta formalizes it.
- `molecule/webui-update/` — new stub module, converge case, and verify
  assertions.
- Live lab system — job 42 / project 23 already aligned with the repo
  (`70c42f852` synced, JT `extra_vars` set); the apply phase re-runs the
  entry point idempotently and launches the job once to confirm the
  verification task passes against the real host.
- No breaking changes: the job's interface (template name, launch, exit
  semantics) is unchanged; only a new failure mode — correctly reporting a
  broken update — is added.
