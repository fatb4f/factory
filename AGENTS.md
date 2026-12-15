# Factory repository instructions

## Engineering issue tracking

Factory engineering work that persists across conversations, runs, graph realizations, substrate work, or project phases must use the repository's GitHub Issues operating model.

Before creating, updating, closing, reopening, or correlating a Factory engineering issue, read in order:

1. `contracts/state/tracker.cue` — shared executable tracker schema;
2. `.github/ISSUES/AGENTS.md` — GitHub Issues projection and reconciliation procedure;
3. the narrow domain/profile/project contract that owns the issue semantics.

GitHub Issues is operational state, not semantic authority.

Keep `engineering-intent` separate from `evidence-derived` issues. A planned Factory change does not establish an external fact, and an observed external event does not become engineering work until explicitly admitted and projected.

Track one primary entity per issue (`graph`, `substrate`, `project`, `worker`, `profile`, `contract`, `adapter`, or `runtime`) and use explicit issue dependencies rather than inferring coupling from repository paths or names.

Correlate by `factory-issue-key`, never by title or GitHub issue number.

## GitHub handoff

Honor issue-only, private-review and approval boundaries. Reuse the issue and
draft PR for the task. Attach a new work issue to its intended parent through
the Sub-issues API and read the parent back. Ask before replacing a conflicting
parent. Record the work issue and parent URLs on the PR. Verify the native PR
association and use closing language only for intended default-branch closure.
For partial work use `Refs` and report any unverified association.

Before editing, confirm the repository, worktree, branch, issue, parent, and
acceptance criteria. Keep private material in its authorized location and mark
GitHub synchronization pending when publication is restricted.

Post a top-level PR Work Summary with the objective, head SHA, changes,
validation, failures or skipped checks, deviations, and remaining work. Update
the issue with evidence for each criterion. Preserve prior milestones when
adding a new one. At each handoff, link issue and PR comments to each other for the same milestone
and head. Record evidence by acceptance criterion, including authorized decision
permalinks when judgment is required. Report merge and issue disposition
separately. Include canonical links, blockers, and the next action. Before
merging, refresh the head, review, check results and disposition. After merging,
verify the merge commit and actual issue state. Structure the final report under
Summary and Validation. Follow the [reporting contract](docs/development/github-governance.md).

## Existing authority model

Continue to place normative semantics at the narrowest CUE authority. Repository procedures, agents, generated projections, execution environments, external tools, GitHub state, and model conclusions remain downstream unless a contract explicitly admits them.

## Project layout and daily operations

For cross-Factory project admission, canonical directory placement, and private
Project/Space reconciliation, start with `operations/AGENTS.md`,
`operations/contract.cue`, and the root `project-layout.cue` instance. Each
admitted project requires one unique canonical directory with `AGENTS.md` and
`contract.cue`, and one canonical ChatGPT Space. An admitted organizational group
may contain project homes; the group itself has no project identity or canonical
Space. Project-to-project hierarchy remains logical and does not create nested
folders. Registered units awaiting admission are candidates,
not an inferred native Project census. Private bindings and acquisition receipts
remain outside Git; incomplete enumeration cannot establish complete reconciliation.

## Monitoring navigation and account consolidation

For the Factory → Monitoring catalog, start with `monitoring/AGENTS.md` and
`contracts/architecture/monitoring-catalog.cue`. OSS Landscapes is a Monitoring
leaf; its research authority remains in `oss-landscapes/contracts/landscape.cue`.
The catalog references existing tasks and authorities without changing their
execution. Keep private account inventories and native operation receipts out
of this public repository.

## Scheduled monitoring notifications

For scheduled monitoring, apply the registered task’s `scheduledNotification.onNoChange` setting at delivery, including when a hosted watch invokes the task directly. Suppress the user notification when comparison against the task’s baseline finds no new reportable data. An unchanged status, repeated observation, new check timestamp or routine artifact write does not warrant an alert.

Use the task’s existing rules for first baselines, reportable changes, failures and coverage gaps. Incomplete acquisition cannot establish an unchanged state. Continue required reports, comparison state and ledger writes on quiet runs. Respond normally to an explicit manual request for results.

## Git task isolation

Keep the primary `main` checkout as the integration mirror of `origin/main`.
For durable work, correlate the stable `factory-issue-key` and reuse its task
branch and worktree. For a new task, choose the start by scope:

- **Project-local work covered by a profile** defaults to a pinned sparse
  worktree. Run `bash scripts/create-task-worktree.sh --project <profile> <type> <issue-number> <slug>`.
  Use `ivac` for IVAC and `monitoring` for the Montréal maker leaf. Record the
  reported baseline. Use `--baseline <full-sha>` for a prior pin or `--full`
  for additional files. A failed profile check requires investigation.
- **Shared, cross-project or unprofiled work** uses a refreshed full checkout.
  Run `bash scripts/create-task-worktree.sh <type> <issue-number> <slug>`
  or use the Codex Worktree action from refreshed main.

Keep one branch and worktree per task. Branch names use
`<type>/<issue-number>-<slug>`, where `type` is `feat`, `fix`, `docs`, `chore`,
`contracts`, or `test`. Never reset or delete an unmerged task to resolve
contention. Use Codex Handoff or switch the other worktree away from the branch.

During pinned work, avoid repeated refreshes and rebases. Use the create-only
publisher for the first push. Review the current target and affected consumers
at integration and validate changes before merging through a pull request.
See the [worktree procedure](docs/development/codex-github-workflow.md).

## IVAC project dispatch

For IVAC regulatory, evidence, case-snapshot or analytical work, start with
[`ivac/AGENTS.md`](ivac/AGENTS.md). That home delegates to the existing dispatcher,
CUE authorities, verified adapters and documentation. Private case facts
remain in source-anchored private snapshots, outside this repository.

## Additional project homes

Start Cyber Incidents, Gym and Opsec work at [`cyber-incidents/AGENTS.md`](cyber-incidents/AGENTS.md),
[`gym/AGENTS.md`](gym/AGENTS.md) and [`security/opsec/AGENTS.md`](security/opsec/AGENTS.md). These homes
route to existing domain contracts and task procedures.

[`compute/AGENTS.md`](compute/AGENTS.md) and [`security/mobile/AGENTS.md`](security/mobile/AGENTS.md)
dispatch to their local contracts. Use Compute’s `domain` binding and admission
decision for its active boundary. Mobile retains its qualification-only entrypoint.

[`security/AGENTS.md`](security/AGENTS.md) owns the organizational group entrypoint
for Mobile and Opsec. It adds navigation and directory placement without merging
their domain authorities, native Projects or canonical Spaces.

## Factory Observatory

Start directory-bound workbook, semantic inspector and lineage work at
[`observatory/AGENTS.md`](observatory/AGENTS.md). Its project contract and
qualification commands compose the shared runtime with the Industrial Signals
reference workbook.

## Shared administration

For offline desired-state checks, start with [`admin/AGENTS.md`](admin/AGENTS.md)
and `admin/contracts/main.cue`. This tooling delegates to the existing state,
packaging and telemetry authorities. It does not enroll projects or activate
services.

## Shared Python stack

For the shared Python-centric compatibility profile, start with
[`python-stack/AGENTS.md`](python-stack/AGENTS.md) and
`python-stack/contract.cue`. Domain-specific adapters remain under their
narrow project, profile or substrate authority.

## OSS Landscapes dispatch

For OSS ecosystem overviews, pending/emerging technologies, trajectories, convergence, AI integration or Python-stack compatibility, read [`oss-landscapes/AGENTS.md`](oss-landscapes/AGENTS.md) and its referenced CUE contracts. Register every manual review through the scoped intake procedure and verify its folder and shared upstream-monitor coverage. Report incomplete registration explicitly.

## ChatGPT Spaces dispatch

For Spaces integration, read [`spaces/AGENTS.md`](spaces/AGENTS.md) and
[`spaces/contract.cue`](spaces/contract.cue). The top-level project owns its
adapter and generated types; its registry identity and offline plan-only
qualification remain unchanged.
