# Python stack operating instructions

Read root `AGENTS.md`, then `python-stack/contract.cue`. The CUE profile owns the
shared compatibility vocabulary: CUE contracts, projected types, Python/Xonsh
orchestration, Pydantic models, custom modules, JSON/Arrow interchange and
Parquet snapshots. It does not replace a domain's narrower semantic contract.

For a stack change, identify the owning layer and its current constrained
instances before changing generated types or adapters. Keep generated models
downstream of CUE; qualify each affected adapter against its source contract.
Runtime dependency pins remain with the adapter or runtime that consumes them.
Do not turn this reference profile into an unverified global dependency lock.

For OSS compatibility research, follow `oss-landscapes/AGENTS.md` and its CUE
contract. For Spaces delivery, follow the Spaces project's own contract and
operating instructions. Shared stack fit does not establish interoperability,
publication capability or successful execution.

Track durable work through `contracts/state/tracker.cue` and
`.github/ISSUES/AGENTS.md`. Validate this profile with
`cue vet -c ./python-stack:pythonstack`. After changing a referenced path, run
`python3 scripts/project_monitoring_catalog.py`, then its `--check` mode and
`python3 monitoring/tests/check_catalog.py`.
