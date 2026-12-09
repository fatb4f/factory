# Python stack

The shared Python-centric compatibility profile lives in
[`contract.cue`](contract.cue); operating instructions are in
[`AGENTS.md`](AGENTS.md).

The processing order is CUE schema → constrained instance → type generation →
Python/Xonsh adapter → processing → validation → evaluation → output.
Pydantic and custom Python modules support runtime validation and integration;
JSON and Arrow are interchange formats, and Parquet holds analytical snapshots.

## Ownership

This folder owns the shared reference profile and its evolution. Each project,
worker or substrate keeps its domain semantics, generated models, adapters,
dependency pins and qualification evidence in its own home. Compatibility with
this profile is an assessment, not a requirement that every external OSS
project use Python.

[`OSS Landscapes`](../oss-landscapes/AGENTS.md) consumes the profile when
evaluating ecosystem fit. [`Monitoring`](../monitoring/README.md) references it
as an authority for that research leaf. Relocating this profile preserves its
`python-centric` identity, version `1.0.0`, and exported values.

## Python packaging

Use the [Factory uv setup and project matrix](packaging-topology.md) for the
shared validation workspace, IVAC and independent environments.

## Validation

From the Factory repository root:

```sh
cue vet -c ./python-stack:pythonstack
cue export ./python-stack:pythonstack -e pythonStack
python3 scripts/project_monitoring_catalog.py --check
python3 monitoring/tests/check_catalog.py
```

Daily operations should select the narrow project or adapter procedure after
reading this profile. This folder does not register a scheduler or enable a
hosted task.
