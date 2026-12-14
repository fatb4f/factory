# Monitoring work and publication

[Monitoring #388](https://github.com/fatb4f/factory/issues/388) coordinates the
project. Its stable key is in [policy](contract.cue). An engineering issue owns
a change. Each [leaf](../README.md) owns its observations, evidence, admission
and notification decisions. An event, failed acquisition or quiet tick does
not by itself open a GitHub issue.

## Start or resume work

1. Read the [tracker](../../contracts/state/tracker.cue), [issue procedure](../../.github/ISSUES/AGENTS.md)
   and the narrow authority in that order. Search open and closed issues for
   the exact `factory-issue-key`. Check the markers, scope and acceptance.
   Reuse the existing child, branch, worktree and PR. A new, independently
   deliverable change gets a keyed child with projected labels. Attach it via
   GitHub sub-issues to #388 or its owning sub-umbrella and read the parent
   back. Resolve conflicting parents explicitly. Record dependencies by key.
2. Inspect `git worktree list`, local changes and open PRs. Use the
   [Factory helper](../../docs/development/codex-github-workflow.md) once per
   new task. Record the full baseline SHA, branch and scope. The primary
   checkout stays on main.

   | Scope | New worktree | Check |
   | --- | --- | --- |
   | Montréal maker leaf only | `bash scripts/create-task-worktree.sh --project monitoring feat "$issue" "$slug"` | [Pinned leaf checks](../montreal-maker-resources/AGENTS.md#local-development) |
   | Catalog, cross-leaf, shared, publication or CI | `bash scripts/create-task-worktree.sh contracts "$issue" "$slug"` | Full history and affected contracts |

   Choose the branch type to match the work. Weekly batches use `chore`.
   Widen an existing sparse checkout when scope expands. Review the new
   inputs and baseline before continuing.
3. From the task worktree, run the read-only adapter with Python 3.12,
   CUE 0.16.1 and authenticated GitHub CLI. Set `key` and `baseline` from the
   issue and provisioning record. For maker work add `--maker`. For a weekly
   batch add `--monday YYYY-MM-DD`.

   ```sh
   python3 -m monitoring.governance.handoff --key "$key" --baseline "$baseline" --bind-session
   ```

   The adapter follows the actual native parent chain, joins the branch to
   the work issue and verifies baseline ancestry against local HEAD and
   cached origin/main. Confirm the recorded pin and checkout contents against
   provisioning evidence separately. The private join uses `CODEX_THREAD_ID`
   or a locally supplied `FACTORY_CONVERSATION_REF`. It validates the conversation,
   host, checkout and execution revision together in memory. Keep any durable
   [private binding](../../contracts/state/workspace-tracking.cue) outside Git.
   Only the public record goes to the tracker. Without a conversation reference,
   omit the flag and report the session unverified. Rebind after handoff.
   No public receipt attests that a particular conversation was used.

## Weekly publication and retries

The [dispatcher](../../.agents/dispatcher/AGENTS.md) still reads main for Toronto
due selection. The invoking host owns repository transport. Before starting a
second invocation, inspect open PRs and local work for a pending publication.
For a weekly repository change use one integration child under #388 with key
`engineering:project:monitoring:integration:weekly-publication-YYYY-MM-DD`
using the Toronto Monday. Reuse that identity across the batch, corrections
and retries. Keep independent engineering fixes on separate children. If a
checkout or the necessary native tools are unavailable, record the precise
blocked step and preserve the last verified state. Do not invent a source
failure to stand in for a failed seal or push.

1. Enumerate pending PRs against main, including older unkeyed branches.
   Inspect their changed paths, fetch their exact heads, and compare the
   selected refs. For example, from a full checkout with these refs available:

   ```sh
   git fetch origin main
   git fetch origin refs/pull/376/head:refs/remotes/origin/pr-376 refs/pull/440/head:refs/remotes/origin/pr-440
   python3 -m monitoring.governance.pending origin/pr-376 origin/pr-440
   ```

   The report is bounded by the supplied heads. Confirm the fetched SHAs and
   resolve changed or missing refs before relying on it. It lists shared task
   dates, same-day retries, candidates at or behind main, and exact HTTPS
   record plus revision matches within one world target. Different records may
   describe the same event. One publication may contain several events.
   Inspect each match against the native baseline before calling it new.
2. If the batch is already staged, resume its review or recover only the
   affected task. Preserve sealed artifacts and the original attempt.
   Reconcile competing dates in order. Never apply an older ledger over a
   newer one. A legitimate same-day retry can have a later timestamp.
   A pending PR cannot suppress due selection on main. There is no
   distributed scheduler lock here.
3. Run the selected task's own procedure and validators. Keep gaps and
   successful results distinct. Never manufacture a successful publication,
   advance a pointer from a failed check, or use normalized admission to
   override native admission. Preserve the independent daily Cyber watch.
   Keep the existing delivery policy, including quiet results.

## Submit, review and reconcile

Use the [PR template](../../.github/pull_request_template.md). Include the
canonical work issue and immediate parent URLs, one `factory-issue-key` line,
the baseline, scope, changed authorities, exact commands, results, gaps and
any deviations. Use `Closes #<child>` only for intended completion on main.
Use `Refs` for partial work. Keep the umbrella open. From the task branch first run
`bash /path/to/full/factory/scripts/publish-pinned-task-branch.sh` using the
full checkout's helper, then push normally. Open or
reuse one PR to main. Do not push to main.

Run the narrow tests during development. For shared work run
`bash scripts/validate-contracts.sh` in the
[CI environment](../../.github/workflows/contract-validation.yml). For
workflow changes also run `bash scripts/test-create-task-worktree.sh`.
The existing contract job runs the offline tests and checks new
world bundles and weekly ledger shape and progression on PRs. Run the first
two commands below in a full checkout. The last command also works in the
maker cone and observes live GitHub data separately from CI.

```sh
python3 -m unittest monitoring.tests.test_governance monitoring.tests.test_governed_watches
python3 -m monitoring.governance.watches --base "$(git rev-parse origin/main)" --head "$(git rev-parse HEAD)"
python3 -m monitoring.governance.handoff --key "$key" --baseline "$baseline" --pr "$pr" --bind-session
```

Repeat the scope flag on the final command. The watch check needs the exact
PR head or the base/head test merge, full history and clean contract inputs.
It evaluates new runs under the five registered world watches using their
native CUE contracts. Industrial Constraints also requires the sealed bytes
and original authority. It rejects edits to retained bundles, collisions,
missing weekly ledger files and timestamp regressions. Downstream projection
and hosted publication require independent evidence.

The handoff reports the repository policy and contract workflow results for
the observed PR, base and head. Check all applicable GitHub jobs, the native
issue association, review decision and outstanding threads separately.
A public declaration or passing tests cannot authorize integration. Record
the reviewed SHA, CI links, criterion evidence and outstanding work on the
child and PR. Repeat checks and review after a head change. Follow the
[shared work lifecycle](../../contracts/state/workspace-lifecycle.cue) when
recording private lifecycle observations.

After authorized merge, fetch main, verify the merge commit on its history,
then read back the affected ledgers, bundles and pointers independently.
Reconcile the issue criteria and state, and retire the worktree using
[Factory cleanup](../../docs/development/codex-github-workflow.md#handoff-and-cleanup).
A failed readback remains open for recovery. Keep hosted receipts private.
