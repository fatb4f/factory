# Offline administration and desired state

Run `bash admin/scripts/ci.sh` from the Factory root with CUE 0.18.0, uv 0.13.13
and CPython 3.12 or later. The first reference case checks two nested virtual
projects without dependencies. It generates no machine changes, enrollments,
schedules, installations or changes to either lock. Temporary checks run in
isolated directories. No project in the Operations catalog is enrolled.

## Public contract

Use the package `./admin/contracts` from the repository root. The entry point
imports one implementation package. Module definitions only depend on each
other and the upstream Factory authorities. The two `profile.cue` inputs stay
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
structured validation rules. The Python generator derives `Capability`,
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
