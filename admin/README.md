# Factory Next administration

Factory Next is an AI-assisted data intelligence platform. The admin project
governs the repository through CUE, Git and GitHub. It uses the shared Python
Stack projector and owns an independent uv lock with no third-party Python
dependencies. A small Python package calls Git and the GitHub CLI directly.

## First run

From the repository root, use Python 3.12+, uv, CUE 0.18.0 and Git 2.37+.
The wrapper uses an isolated, locked, offline uv environment. Only the live
GitHub read requires an authenticated `gh` with read access. The full evidence
suite pins uv 0.13.13.

```sh
./admin/factory-admin status
./admin/factory-admin validate
./admin/factory-admin worktrees
./admin/factory-admin upkeep
bash admin/scripts/ci.sh
```

Commands print JSON. Exit 0 means the command completed. Inspect the
`actions`, `verified` and `daily` fields for outstanding work. Invalid or
unavailable inputs to a requested validation return a nonzero exit.
Only worktrees and conversations have an explicit `--apply` mode. A plan
does not reserve a path or a commit. Run against a trusted checkout while
other writers are idle.

## Git maintenance

Refresh the cached tracking ref separately. The adapter never fetches, pushes,
resets, force-removes or deletes a branch. The primary checkout stays in place.
This example plans a new task. Use a fresh issue-specific topic. Add `--apply`
to each operation after checking its plan and before using its result.

```sh
git fetch origin main
./admin/factory-admin worktrees main
topic=feat/123-example
./admin/factory-admin worktrees integration --topic "$topic"
# After committing in the integration checkout
./admin/factory-admin worktrees test --topic "$topic" --pin "$(git rev-parse "$topic")"
# After the PR has been integrated and origin/main refreshed
./admin/factory-admin worktrees reconcile
./admin/factory-admin worktrees prune --kind test --topic "$topic"
./admin/factory-admin worktrees prune --kind integration --topic "$topic"
```

The default home is a sibling `factory-worktrees` directory. Set
`FACTORY_WORKTREE_ROOT` to override it consistently. The persistent
`admin-main` mirror is detached at cached `origin/main`. Use it for private
filing. The topic and pinned test checkouts are disposable. Sparse paths come
from `contract.platform.git.profile`. The existing telemetry import requires
Compute CUE files. No compute service or domain project runs.

Removal requires the adapter's ownership marker, a clean checkout including
ignored files, a current mirror and ancestry proof for both the checkout and
the local topic. Squash and rebase merges can require manual review. An
interrupted setup without a marker is unmanaged and must be inspected.

## GitHub and admission

```sh
key=$(cue export ./admin/contracts -e adminTracker.issue.key --out text)
./admin/factory-admin github --issue 447 --pr "$PR_NUMBER" --key "$key"
./admin/factory-admin validate --admission /private/proposal.json
./admin/factory-admin validate --delivery /private/delivery.json
```

Supply `PR_NUMBER` for the relevant PR. Use `--milestone TITLE` to check an
optional milestone. Use `--fixture FILE` for offline replay of REST-shaped
`pr`, `issue`, `reviews` and `runs` as shown in [the tests](tests/test_github.py).
The GitHub adapter reports evidence gaps and proposes managed label repairs
for the admin issue. It never edits the tracker. CI must match the PR head and
base. Codex review is advisory. Missing reviews, conflicting dispositions and
self-approval require separate inspection. A successful read cannot authorize
a merge or close an issue.

[Admission and delivery examples](tests/test_platform.py) exercise both CUE
gates. Admission requires scoped outputs, a declared integration, dependency
keys, validation criteria, a placement and evidence. Python owners also declare
their profile, manifest and lock. Delivery links a filed conversation to the
issue, topic, PR, CI, Codex review, owner acceptance and delivered revision.
Validation checks the submitted declarations. Operations retains control of
actual enrollment and private Space verification.

## Daily private filing

Provide a local export under `~/ChatGPT/YYYY-MM-DD/<slug>/` for each
conversation. Include exactly one `raw.md`, `raw.txt`, `raw.json` or
`raw.jsonl`, a reviewed `summary.json`, and optionally a flat `generated/`
directory. A synthetic summary follows. The two numbers are optional.

```json
{
  "project": "admin",
  "summary": "Keep the example project's lock independent.",
  "issueKey": "engineering:adapter:example:integration:sample",
  "issue": 2,
  "milestone": 1
}
```

```sh
./admin/factory-admin conversations
./admin/factory-admin conversations --apply
```

The default day is yesterday in the host's local time. Override with
`--date YYYY-MM-DD` and `--source PATH`. Run the second command daily from
the persistent mirror after the exports are ready. No scheduler is enabled.
Only explicitly tagged admin exports are filed. This adapter ingests supplied
summaries and cannot enumerate Desktop history. Unclassified entries remain
in place and prevent archive recommendations.

The ignored local directory `admin/.agents/transcripts/YYYY-MM-DD/` holds the
raw files, summaries, `generated/<slug>/` and a CUE-validated `index.json`
with SHA-256 digests. A repeated run verifies the existing day and refuses
a changed snapshot. Only verified days older than 72 hours can produce archive
candidates. Keep a separate backup. Deleting the checkout can remove its ignored
files. Never force-add this directory or publish private exports.

## Updating the Python project

Edit [profile.cue](profile.cue) before regenerating the manifest. Review any
dependency addition against the current standard-library scope. Keep each
fixture lock independent.

```sh
python3 -B python-stack/project_to_toml.py generate admin
uv lock --project admin --offline
python3 -B admin/scripts/project_types.py
./admin/factory-admin validate
```

## Offline administration and desired state

Run `bash admin/scripts/ci.sh` from the Factory root with CUE 0.18.0, uv 0.13.13
and CPython 3.12 or later. The first reference case checks two nested virtual
projects without dependencies. It generates no machine changes, enrollments,
schedules, installations or changes to either lock. Temporary checks run in
isolated directories. No project in the Operations catalog is enrolled.

## Public contract

Use the package `./admin/contracts` from the repository root. The entry point
imports one implementation package. Module definitions only depend on each
other and the upstream Factory authorities. The independent `profile.cue` inputs stay
at their uv roots so Python Stack can project each manifest independently.

```sh
cue export ./admin/contracts -e contract --out json
cue export ./admin/contracts -e contract.governance.architecture
cue export ./admin/contracts -e tracker.issue.authority
python3 -B admin/scripts/project_types.py --check
```

The [serialization adapter](scripts/contract_io.py) reads the concrete plan.
`verify_serialized(payload)` compares parsed JSON against a fresh export. It
accepts different whitespace and object key order. It rejects omitted fields,
duplicates, extra keys, changed values and reordered lists. CUE still owns the
structured validation rules. The Python generator projects CLI policy and derives `Capability`,
`Disposition` and `Status` as literal types from the projection vocabulary.

The governance extension adopts the [Python Stack pipeline](../python-stack/contract.cue).
The observer supplies a `#Measurement`. The reconciler adds the witness to form
an `#Observation`, validates the complete sample, derives the assessment and
checks the metric projection. The [architecture tests](tests/test_architecture.py)
compare the declared files and public exports against the checkout. CI also
checks the generated types, registry projection and evidence history.

For a new fragment, add the module file and declare its public symbols in
`#Architecture.modules`. Forward those symbols in `main.cue`, regenerate any
changed types and run CI. The policy digest includes the entry point and all
nested fragments. Start a new evidence series after this migration.

## Contract and responsibilities

| Fragment | Role |
| --- | --- |
| [main.cue](contracts/main.cue) | Composes the public `#Contract` and forwards validation schemas, projections and tracker state. |
| [architecture.cue](contracts/modules/architecture.cue) | Extends governance with the module inventory, ownership, pipeline, evidence and CI boundaries. |
| [platform.cue](contracts/modules/platform.cue) | Constrains admin permissions, the project intake gate and issue projection. |
| [lifecycle.cue](contracts/modules/lifecycle.cue) | Validates private daily indexes and completed deliveries. |
| [projection.cue](contracts/modules/projection.cue) | Defines the serialization interface, generated vocabulary and adapter roles. |
| [governance.cue](contracts/modules/governance.cue) | Constrains resources, operations, gates, witnesses and the tracker projection for #438. |
| [projects.cue](contracts/modules/projects.cue) | Gives each explicitly selected root a unique ID, two reviewed artifact digests and its own lock. |
| [upkeep.cue](contracts/modules/upkeep.cue) | Defines the evidence lifetime and the owner's next action. No change is applied automatically. |
| [evidence.cue](contracts/modules/evidence.cue) | Joins observations by position, ID and root, then derives three comparisons per project using the shared [state contract](../contracts/state/capability-reconciliation.cue). |
| [monotonic.cue](contracts/modules/monotonic.cue) | Checks sequence, time, predecessor, policy, revision and preservation of the complete prior prefix. |
| [filing.cue](contracts/modules/filing.cue) | Checks one-to-one preservation of private record digests, category and status. Only synthetic examples belong in Git. |
| [telemetry.cue](contracts/modules/telemetry.cue) | Projects bounded metrics and a separate optional inference schema. See [Weaver checks](telemetry.md). |
| [ci.cue](contracts/modules/ci.cue) | Defines the toolchain, phases, exit codes and aggregate output policy for the [CI adapter](scripts/ci.sh). |

The [Lattice kernel](https://github.com/fatb4f/lattice/blob/4148dc1a2d1adfa0782e93e89ea402ce41c56d35/meta/kernel.cue)
motivates a closed operation set and fixed rights. Its
[control profile](https://github.com/fatb4f/lattice/blob/4148dc1a2d1adfa0782e93e89ea402ce41c56d35/profiles/control/schema.cue)
separates setpoints, measurements and feedback. Here the plan sets the desired
state, independent byte reads and uv supply observations, CUE decides agreement,
and the adapter recommends an action. An owner must review any change. This
design borrows the pattern without importing Lattice or claiming equivalence.
Weaver checks the metric vocabulary. Telemetry alone cannot prove agreement.

## Evidence and replay

`check` prints only aggregate results. Exit 0 means all requested checks agreed,
1 means measured drift, and 2 means missing evidence or invalid input. Missing
evidence takes priority over drift. Each observation uses Unix milliseconds.
A comparison is current for less than one hour from its observation.

For a local demonstration use a private directory outside the checkout. Keep a
trusted copy of each head separately for actual verification.

```sh
umask 077
proof="$(mktemp -d)"
python3 -B admin/scripts/reconcile.py record > "$proof/first.json" 2> "$proof/first.head"
head_one="$(cat "$proof/first.head")"
python3 -B admin/scripts/reconcile.py replay --prior "$proof/first.json" --expect "$head_one"
python3 -B admin/scripts/reconcile.py record --prior "$proof/first.json" --expect "$head_one" > "$proof/second.json" 2> "$proof/second.head"
python3 -B admin/scripts/reconcile.py replay --prior "$proof/second.json" --expect "$(cat "$proof/second.head")"
```

A witness binds the measured values to the project ID, root, tooling, observation
time, policy digest and Git HEAD. Entries hash canonical JSON with sorted keys and
compact separators, excluding their own digest. The verifier checks the chain
against the supplied checkpoint and rederives the latest result. New evidence may
legitimately change agreement into drift. Hashes establish integrity relative to a
trusted checkpoint. They cannot authenticate an observer, prove a clean working
tree or establish the current filesystem state. Use a fresh check for that.
Run on a trusted, quiescent checkout. A different revision or policy needs a
new series. Retain earlier evidence separately.

## Maintenance and limits

1. Review the independent owner profile, regenerate TOML with the existing
   [Python Stack projector](../python-stack/project_to_toml.py) and have uv
   resolve the lock in an isolated review checkout. Parent and child CUE packages
   have different names to avoid implicit inheritance.
2. Review the diff and the SHA-256 of both artifacts before changing
   `contracts/modules/projects.cue`. The observer first verifies the owner's projection against
   the reviewed manifest hash. It reads the actual bytes independently.
3. For these static fixtures only, copy those bytes to a temporary directory
   and run `uv lock --check --offline --no-build --no-config` with interpreter
   downloads disabled. A missing file or unsupported resolver outcome stays
   unknown. An unrecognized nonzero exit does not prove staleness.
4. Run the CI adapter again. A later observation is a new entry. Never edit
   an earlier receipt to reflect the correction.

The independent profile follows [Factory's packaging decision](../python-stack/packaging-topology.md).
A [uv workspace](https://docs.astral.sh/uv/concepts/workspaces/) has shared
resolution. Workspace membership, extra configuration, build backends, package
indexes and dependency graphs require separate qualification. The observer
does not discover arbitrary directories or run package code.
