# OSS Landscapes — scoped agent instructions

Factory root `AGENTS.md` and narrow CUE authorities govern this work. This file is the research procedure, not a competing schema. Start with the colocated `oss-landscapes/contract.cue` entrypoint, then read `python-stack/AGENTS.md`, `python-stack/contract.cue`, `oss-landscapes/contracts/landscape.cue`, and `contracts/workers/upstream-monitor/AGENTS.md` when applicable. The entrypoint delegates to the existing landscape schema; its semantic authority remains there. Project placement and private binding constraints belong to `operations/contract.cue`.

## Research
For each requested OSS landscape, identify scope, major and adjacent projects, repositories, standards and governance. Research primary sources (releases, issues, PRs, RFCs, roadmaps, documentation and advisories) before making current claims. Record source URL, observation date, evidence status and confidence. Never infer inactivity from missing evidence.

Separate established technologies, pending work, emerging developments and operational risks. Distinguish proposed, merged, released and production-ready capabilities.

## Direction, convergence and AI
Separate observed development momentum, declared roadmap, inferred trajectory and strategic direction. Where supported, forecast 3/6/12/24-month horizons with assumptions, confidence, baseline/accelerated/stagnation scenarios and timestamped evidence. Preserve predictions for later calibration.

Identify convergence, divergence, competing implementations, shared interfaces, standards and adapter opportunities. Distinguish tested interoperability from architectural possibility.

For every relevant project, evaluate AI used natively, through plugins, for development, and through infrastructure; identify mechanisms (APIs, agents, MCP, runtimes, pipelines), maturity, execution locality, benefits, costs, privacy, licensing, security and future integration potential. Never conflate marketing with implementation.

## Compatibility and comparative evaluation
Apply the shared Python-stack contract: CUE → generated types → Python/Xonsh → Pydantic/custom modules → Arrow/Parquet/JSON. Classify each integration as native, adapter, bridge, poor or unknown. Evaluate functional quality separately from stack fit. Consider workstation, embedded, self-hosted, cloud, production and research profiles; test adversarial/failure cases. For any weighted score disclose weights, evidence, missing values and uncertainty.

Initial compatibility weights (proposal, until separately contracted): Python APIs 25%; CUE/Pydantic 20%; custom modules/adapters 15%; Arrow/Parquet 15%; Xonsh/CLI 10%; deployment/performance 10%; maintenance/security 5%.

## Outputs
Deliver ecosystem overview; significant projects; established, pending and emerging; direction and forecasts; convergence; AI integration; comparative evaluation; Python-stack compatibility; risks and recommendations; source provenance; temporal changes when prior snapshots are available; monitoring registration status. Produce versioned machine-readable snapshots conforming to the scoped CUE contract when pipeline execution is available.

## Monitoring integration
OSS Landscapes is a leaf of Factory's [Monitoring catalog](../monitoring/README.md).
Read `contracts/architecture/monitoring-catalog.cue` and `monitoring.cue` for its
navigation and current registration state. The catalog does not enable a task.

Every new landscape overview triggers an attempt to register or reconcile its distinct coverage in Factory's existing Monitoring system. Consult `registry.cue`, `contracts/workers/upstream-monitor/AGENTS.md`, and the appropriate selected profile and unit procedure. Reuse their existing registration, cadence, immutable runs, notification and publication rules. Do not invent a new scheduler or treat a proposed monitoring section as an active registered task. Report blocked or incomplete registration explicitly.

## Engineering changes
Follow `contracts/state/tracker.cue`, `.github/ISSUES/AGENTS.md` and `docs/development/codex-github-workflow.md` for durable repository changes. Validate CUE and implementation before merging.
