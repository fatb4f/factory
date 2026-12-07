# Qualification roadmap

| Phase | Scope | Exit evidence |
| --- | --- | --- |
| R0 — offline projection | Closed CUE authority, projected types, pinned GET-equivalent local Git reads, literal Markdown, three-way dry-run, redacted discovery | Reproducible generated files. Local positives and negatives pass without Space credentials. |
| R1 — supervised native handoff | Use a disposable Page and, separately, a native template copy in the intended account. Verify structural block round trips and observed revision/hash behavior. | Create/read/edit/readback succeeds on that surface. Non-managed blocks survive and stale observations cannot authorize a second mutation. Template lifecycle and canonical Markdown behavior recorded. |
| R2 — GitHub-triggered dry-runs | Qualify one repository + ref + path allowlist. Compare a supported PR event with periodic reconciliation for missed events/direct pushes; resolve the authoritative ref to a commit on each run. | Demonstrate duplicate-event suppression, private-repository access where applicable, unchanged detection and an outage test. Writes remain supervised until the running identity and permissions are qualified. |
| R3 — gated scheduled writes | Only if supported, qualify the actual headless runtime or ChatGPT schedule and its least-privilege access. Add publication receipts and post-write readback. | End-to-end GitHub-to-Page proof with failure/retry tests, bounded timeouts and verified state advancement. Otherwise keep supervised handoff. |
| R4 — lifecycle and scale | Template version migration, multiple Space bindings, audit and rollback. | Rehearse a migration on a disposable copy, verify human sections remain intact, and record rollback evidence. |

The design follows a declarative reconcile loop with Git/CUE as reference
state, a fresh Page observation as feedback and a plan as the output. R0 has
no actuator. A possible future writer must enforce read/compare/write
preconditions, then read back before advancing the baseline. A timeout or
incomplete read is unknown, not unchanged. Quiet notification rules belong to
a future registered monitoring task.

## R0 evaluation profiles

| Profile | Expected result |
| --- | --- |
| Operator previews a new template or source update | Identical input has deterministic output with commit, path and blob provenance |
| Maintainer rereads an unchanged Page | No replacements |
| Reviewer edits a managed block or loses a mapping | Whole batch blocked, no baseline change |
| Source contains fences or markup | Literal fenced preview, no instructions executed |
| Bad source or malformed metadata | Reject wrong origin, absent commit, path traversal, symlinks, oversized/non-UTF-8 blobs and duplicate identifiers |
| Valid account with read access only | Read evidence remains separate from write qualification |

The offline suite tests these decisions. It does not measure real Page write
success, event delivery latency or preservation after a native mutation.
