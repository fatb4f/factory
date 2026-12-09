# Monitoring results (qualification scaffold)

Authority: [contract.cue](contract.cue). The results directory is for admitted, normalized monitoring projections, not raw source records.

Proposed flat-per-target layout:

```text
monitoring/results/<target-id>/
  <run-id>.json
  <run-id>.md
  index.json
```

Each run exports a CUE-constrained JSON envelope, then projects Markdown for human review. Immutable run files are append-only; index updates require validated admission and atomic replacement. This first commit defines the schema and agent procedure only: it does not claim an executable projector, qualification, or Review Desk integration.

Tracking: https://github.com/fatb4f/factory/issues/386
