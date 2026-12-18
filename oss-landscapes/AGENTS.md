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

For every manual landscape review, register the request before reporting the
review complete. Reconcile by stable public scope, including synonyms. A new
scope gets one folder. A later review of the same scope adds a new public request
slug to that folder. Retries reuse the same slug. Split distinct scopes and give
each a separate slug. Do not use private thread IDs, user text, native bindings
or credentials. Scheduled refreshes do not register themselves.

1. Inspect `monitoring/oss-landscapes/schedule.json` and compare scope and sources.
   Follow the root issue and worktree procedure. Select verified primary URLs.
2. Run the intake command below, repeating `--source` for all new sources.
   The existing title must match for an existing ID. The adapter preserves
   previous requests and sources. It validates the entire proposed schedule
   before writing and regenerates the catalog and schedule projections.

   ```sh
   python3 scripts/landscape_registration.py <scope-id> --title '<public title>' \
     --request <public-review-slug> --source https://github.com/owner/repository
   python3 scripts/project_monitoring_catalog.py --check
   python3 monitoring/tests/check_landscapes.py
   ```

3. With GitHub-only access, prepare the same registration and projections on a
   task branch and require the validation checks. Confirm the returned request
   and path in the selected profile's schedule on current main before claiming
   registration. Report `pending` with branch/PR when awaiting integration or
   `failed` with the blocker if the write or validation failed. Never silently
   skip enrollment. Include the registration reference and distinguish repository
   configuration, hosted activation, baseline and latest run in the review.

For a machine-readable completion receipt, validate the public request slug
and research snapshot together with `cue vet -c . receipt.json -d '#LandscapeReview'`.
The receipt has fields `request` and `snapshot`. For specialized security training,
also include the [training assessment](contracts/specialized-security-training.cue)
as described in the [weekly procedure](.agents/AGENTS.md#specialized-security-training).
For PORTAL networking, include the [project assessments](contracts/portal-networking.cue)
as described in the [weekly procedure](.agents/AGENTS.md#portal-networking).
The scoped check binds identity,
title and registration reference to current coverage. The historical research
schema alone cannot establish enrollment.

CUE gathers `monitoring/oss-landscapes/<scope-id>/registration.json` directly.
Read `landscape-schedule.cue`, the registered profile and
`oss-landscapes/.agents/AGENTS.md` for the shared Monday task. Keep specialist
profile admission separate. Do not create per-topic schedules or another
dispatcher. A repository check cannot discover a request that never reached
intake.

## Engineering changes
Follow `contracts/state/tracker.cue`, `.github/ISSUES/AGENTS.md` and `docs/development/codex-github-workflow.md` for durable repository changes. Validate CUE and implementation before merging.

## Offline presentation

From the Factory checkout, run `python3 oss-landscapes/presentation.py <full-commit>`
for the registry. Add `--weekly <expected-UTC-run-ID>` for a specific scheduled
review, or `--manual <repository-relative-public-receipt.json>` for a manual
review at that revision. The weekly selector is an explicit freshness input.
Missing publication yields a registry with a gap. A mismatched or unverified
publication exits nonzero. The standards section uses the weekly adapter's
Python dependencies and records a reporting gap if that projection fails.

The default output is the versioned JSON model. Use `--html` for the complete
static table, `--outline` for logical Page sections, or `--detail <scope>` for
one landscape. Only use reviewed public input. Source text is literal and
links resolve to verified Factory blobs at the selected commit.

For a local rehearsal, `--review baseline.json observed.json` compares two
logical observations of the same outline using the Spaces three-way comparison.
Each has the outline's `version` and `detail` plus a `managed` list of mapped
section IDs, exact titles and digests. Supply the mapping from a complete,
independent observation. The human decision section is outside that list.
Conflicts produce an empty replacement list and exit nonzero. The command
writes stdout only and needs no native bindings or credentials.
