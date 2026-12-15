# Monitoring navigation and inventory procedure

Read root `AGENTS.md`, `monitoring/contract.cue`, `contracts/architecture/monitoring-catalog.cue`,
`monitoring.cue`, `registry.cue`, and `monitoring/consolidation.md` first.
The catalog owns navigation and reconciliation constraints. Read the selected
task's narrow semantic authority and procedure before acquiring or interpreting
monitor evidence; this directory does not replace those authorities.
The colocated `contract.cue` is a delegating project entrypoint; the narrower
architecture schema remains the catalog authority. Project placement and private
binding constraints belong to `operations/contract.cue`.

For durable work and publication, follow the [Monitoring handoff](governance/README.md)
and [CUE contract](governance/contract.cue). Resolve the keyed child under
[Monitoring #388](https://github.com/fatb4f/factory/issues/388) and its native
parent before provisioning. Reuse the task worktree and PR. Keep conversation
and host bindings private. Validate the observed PR head and read back main
before treating any proposed ledger or run as integrated.

Edit CUE instances, then run `python3 scripts/project_monitoring_catalog.py`.
Do not edit generated `README.md` or `catalog.json` by hand. Validate with
`python3 scripts/project_monitoring_catalog.py --check` and
`python3 monitoring/tests/check_catalog.py` using the repository CUE version.

Keep private account inventories and native operation receipts outside Git.
Coverage, execution observations and lifecycle proposals must retain their
explicit status. No catalog operation executes a task, writes a Space, changes
access, enables an automation or deletes source history.

For every OSS review, follow [the intake procedure](../oss-landscapes/AGENTS.md#monitoring-integration).
The selected profile consumes one registration per scope under `oss-landscapes/`
in this directory. Its generated `schedule.json` is checked by the catalog
projector. Run `python3 monitoring/tests/check_landscapes.py` for intake,
dispatcher binding, projection drift and run coverage tests.

For Montréal maker leaf work, use the [Monitoring pinned worktree
profile](worktree.cue) and [local validation
procedure](montreal-maker-resources/AGENTS.md#local-development). The sparse
profile is qualified for this leaf and not for the cross-domain catalog
projector. Use a full checkout for catalog, registry, shared contracts or CI.
