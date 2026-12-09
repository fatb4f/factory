# Factory Python environments

[Rollout #416](https://github.com/fatb4f/factory/issues/416) applies the projector
qualified under #338. The [workspace declaration](rollout.cue) lists every member
and independent environment. The [packaging contract](packaging.cue) owns the
shape of the inputs. Each consumer owns its direct pins. uv resolves transitive
dependencies and writes each lock. Operations retains project placement.

| Project | Resolution and use |
| --- | --- |
| Factory root | Workspace owner. The validation project supplies pytest for the full suite and the separate latest-stable Compute admission job. |
| [IVAC](../ivac/profile.cue) | Explicit workspace member. Shares the root lock and environment. Run regulatory and analytical checks on Python 3.15.3. |
| [Spaces](../spaces/profile.cue) | Independent. Keep the formatter and Xonsh pins local. |
| [Cyber Incidents](../cyber-incidents/profile.cue) | Independent minimal environment for the weekly adapter. |
| [Defensive Monitoring](../monitoring/defensive/profile.cue) | Independent. Imports the Cyber direct pins and adds reference, telemetry and analytical dependencies. |
| [Montréal](../monitoring/montreal-maker-resources/profile.cue) | Independent, dependency-free tooling with a separate sparse checkout. |
| [Observatory](../runtime/observatory/profile.cue) | Independent rendering checks use Ibis 12 without the DuckDB adapter. |
| [Packaging fixture](tests/packaging-fixture/profile.cue) | Independent synthetic installable package with its own toolchain. |

The rollout covers the existing Python installation steps and requirements
files. Compute admission runs tests only. No Compute harness, worker activation,
external native tools or new distributions are installed by a checkout.
Other domains use their existing standard-library or non-Python workflows.

## Toolchain and compatibility

The [packaging contract](packaging.cue) pins the validation interpreter and
CLI releases. Install the exact CPython release before syncing if uv cannot
download it yet. Refresh the fixture copy with
`cue export ./python-stack:pythonstack -e toolchain | jq . > python-stack/tests/packaging-toolchain.json`
and match the setup steps in CI. The module language declaration remains the
CUE syntax baseline. Poppler stays pinned for retained text extraction.

[Qualification #419](https://github.com/fatb4f/factory/issues/419) selects stable
releases with two compatibility constraints.

- datamodel-code-generator 0.110.0 requires isort below 9 for its isort extra.
  The formatter locks resolve to 8.0.1.
- IVAC and defensive Monitoring use SQLGlot 30.17.0. With Ibis 12.0.0 and
  DuckDB 2.0.1, 30.18.0 and 30.39.0 produced a nameless `DROP VIEW IF EXISTS`
  during table creation. Recheck table creation and the Monitoring replay
  before lifting the pin. Observatory resolves SQLGlot independently.

## Prepare and validate

From a full checkout use uv 0.13.13, CUE 0.18.0 and CPython 3.15.3 for the
repository suites. The Gazette checks also require Poppler 24.02.0.

```sh
python3 python-stack/project_to_toml.py check --all
uv sync --locked --all-packages --python 3.15.3
. .venv/bin/activate
python python-stack/tests/check_rollout.py
bash scripts/validate-contracts.sh
bash scripts/validate-ivac-regulatory-integration.sh
```

Use `--all-packages` to include IVAC. A bare root sync selects only the root
project. In a sparse IVAC checkout use `check .` instead of `check --all` and
run the [IVAC checks](../ivac/AGENTS.md). To prepare a separate project use
`uv sync --locked --project spaces --python 3.15.3`, substituting its directory.
Run its commands with `uv run --locked --project spaces …` so child processes
use that environment too. Each checkout owns its environments. Leave
`UV_PROJECT_ENVIRONMENT` unset to avoid sharing one across checkouts.

## Update a dependency

1. Change the owning CUE profile and record the pin selection evidence.
2. Run `python3 python-stack/project_to_toml.py generate --all` in a full checkout.
   Use `generate .` for the root and IVAC only. Regenerate both Cyber and defensive
   manifests when changing shared Cyber pins.
3. Run `uv lock --upgrade --python 3.15.3` at the root for workspace changes or
   `uv lock --upgrade --project <directory> --python 3.15.3` for each changed independent
   project. Review transitive changes and commit manifests and locks together.
4. Keep the legacy requirements lists aligned for older external consumers.
   The rollout check compares their direct requirements to the projected manifests.
   CI installs from the locks. Repeat the checks above and the affected project tests.

A first sync may need network access. After preparation, add `--offline`
to replay a locked sync from the local cache. If resolution fails, review
the declared pins and restore the last reviewed set together. Do not bypass
the lock check or reuse another checkout’s environment. Native toolchain
versions remain separate from Python dependencies.

## Fixture boundary

The project profile owns the package configuration. The resolution profile
describes where uv resolves, locks and builds the environment. The projector
validates a concrete independent profile against the shared CUE contract and
exports TOML natively. The fixture checks do not need generated Python types.
A future typed consumer can project a CUE wire schema into generated Python
types and validate again at its adapter boundary.

The fixture CI job uses the exact pins in
[`packaging-toolchain.json`](tests/packaging-toolchain.json) in a separate job.
The interpreter must match the projected `requires-python` exactly. Run from the repository root:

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
