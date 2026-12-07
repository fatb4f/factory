# Factory packaging qualification for #338

This is a proposed topology decision, not an admission or migration. The
inventory is bounded to Factory at `cf956d3a6f7b9a007c9eb507fb3bbe2eec65d45c`.
Operations' [project layout](../project-layout.cue) still owns canonical placement.
Root engineering reviews packaging topology with each project owner. Python Stack
owns the shared packaging vocabulary and projector. Project owners maintain their
configuration and direct pins. uv owns resolution and the lock.

## Placement and resolution

At the reviewed baseline there were no tracked `pyproject.toml`, `uv.toml`,
or `uv.lock` files. Existing workflows use requirements files, CI toolchain
settings, or standalone adapters. Being a layout project or registered unit
does not make a directory a package. No live project is enrolled by this decision.

| Canonical home | Configuration owner | Resolution recommendation |
| --- | --- | --- |
| `python-stack` | Python Stack | Independent synthetic fixture only. The reference profile itself is not a distribution. |
| `spaces` | Spaces adapter | Keep independent. CI installs `scripts/requirements-chatgpt-spaces.txt`. Packaging migration is deferred. |
| `ivac` | IVAC regulatory adapter | Keep independent. CI installs `scripts/requirements-ivac-regulatory.txt`. Packaging migration is deferred. |
| `monitoring` | Monitoring, with narrow adapter owners | Defer packaging. The defensive adapter has its own requirements. The catalog does not own all monitored dependencies. |
| `cyber-incidents` | Cyber Incidents, with the upstream-monitor profile owner | Defer packaging. The weekly worker's requirements stay with its realized implementation under `projects/cyber-incidents`. |
| `oss-landscapes` | OSS Landscapes | Defer packaging. Landscape registration and the shared watch do not imply a project package. |
| `operations` | Operations | Defer packaging of repository validation scripts. Keep placement independent of Python resolution. |
| `compute` | Compute qualification, under Operations until admitted | Defer. Candidate first installable member of a limited root tooling workspace only after #326 admission, #340 review, and a separate packaging decision. |
| `gym`, `security/opsec`, `security/mobile` | Respective narrow project homes | No package is proposed in this slice. Do not infer one from adjacent scripts or research. |

Propose independent resolution by default. A future workspace would need an
explicit member list, evidence that members can share Python and dependency
constraints, and a workspace-owned lockfile. Review effective root uv
configuration and any member source overrides. The shared resolution and
environment are not boundaries for dependency or runtime isolation. External
native toolchains retain their own pins and qualification. Registry candidates
without an admitted canonical package are deferred, not silently assigned a home.

### Spaces and IVAC compatibility

On uv 0.13.13 and CPython 3.12.13, compiling the original requirements together
failed on the exact Pydantic requirements, `2.14.4` for Spaces and `2.14.0`
for IVAC. Using copies with both set to the then-current stable
`2.14.4` resolved and installed 44 packages. This demonstrates resolution
and installation on the tested host, not adoption, universal compatibility,
or workspace eligibility. Neither project's source pins changed.

## Fixture boundary

The project profile owns the package configuration. The resolution profile
describes where uv resolves, locks and builds the environment. The projector
validates a concrete independent profile against the shared CUE contract and
exports TOML natively. The fixture checks do not need generated Python types.
A future typed consumer can project a CUE wire schema into generated Python
types and validate again at its adapter boundary.

The fixture CI job uses the exact pins in
[`packaging-toolchain.json`](tests/packaging-toolchain.json) independently of
Factory's existing toolchains. The fixture's `requires-python` is package
metadata, not the exact test interpreter pin. Run from the repository root:

```sh
python python-stack/tests/check_packaging.py
```

The harness uses an isolated uv cache, locks nothing at test time, prepares
artifacts via a locked sync, then syncs a fresh environment offline in a second
worktree. Keep each checkout's environment in its own `.venv`. For recovery,
discard the failed candidate environment and recreate it from the last reviewed
TOML and lock. Do not change another checkout or repair the operator environment
in place. uv locks project dependencies, not the isolated build requirements
implicitly. The fixture pins its direct build backend and the offline test needs
the prepared build artifacts in the uv cache.

## Handoffs awaiting review

- **Operations and root engineering** review the proposed project-local
  `<project-root>/chats/` and `src/chats/projectless/` fallback. Client
  adapter owners must verify what selectors actually support. Track stable
  project/chat identity independently of the workspace association, source
  location, actual transcript availability, provenance and publication.
  Reassignment keeps identity and history. Verify path confinement, missing or
  duplicate artifacts and rollback before any changes. Raw or sensitive
  material stays local and unpublished by default. No client or placement
  changes are proposed here.
- **Compute** receives the independent-by-default and explicit-admission
  constraints above. #326 and #340 retain authority over implementation review,
  prepared release isolation, native recovery, the CLI/Xonsh interface and
  instruction projection. A fixture offline sync is not evidence of Compute
  offline startup, recovery or client consumption.

Owner disposition and integration review are not established by this document.
