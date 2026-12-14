# Factory Observatory

Start here for directory-bound workbooks, semantic inspection and lineage views.
The [project contract](contract.cue) exposes the shared binding, inspection and
render types consumed by the project gates.

## Inspect a workbook

Resolve the directory and its subject through an admitted
[`DirectoryBinding`](../contracts/state/workbook.cue). For an inspection, bind
that same subject to an immutable inspection projection digest and its allowed
roots. [The industrial reference workbook](../world/industrial-signals/workbook.py)
exposes `bind` and `evaluate_inspector` for the logical model, integration model
and lineage views. Its graph and workbook inputs belong to Industrial Signals.

Follow the [semantic context](../contracts/state/semantic-context.cue),
[Analytics IR](../contracts/state/analytics-ir.cue) and
[introspection](../contracts/state/introspection.cue) contracts when interpreting
the result. The [shared runtime](../runtime/) implements bounded navigation,
analytical lowering and rendering. The [architecture](../docs/architecture/factory-observatory.md)
and [introspection design](../docs/architecture/factory-observatory-semantic-introspection.md)
explain the authority and lineage boundaries.

## Validate the project

Run these commands from the repository root with CUE 0.16.1 and Python 3.12.

- `bash observatory/validate-v1.sh` checks the semantic runtime, presentation adapter and industrial reference workbook.
- `bash observatory/validate-inspector-experience.sh` exercises the workbook and renders its lineage through Ibis, Rich and Structurizr. The [Observatory workflow](../.github/workflows/observatory-validation.yml) supplies the pinned Python packages, Java and Structurizr validator.

[Factory Operations](../operations/AGENTS.md) owns project placement and private
Space reconciliation. Admission evidence is recorded in the [project layout](../project-layout.cue).
