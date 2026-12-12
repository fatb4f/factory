# GitHub governance reporting

The [CUE contract](../../github-governance/src/factory_github_governance/contracts/contract.cue) defines the evidence
inventory, declaration, five check results and status mapping. The Actions
workflow reads a PR as data and executes the base repository revision. It
publishes the observed SHA, per-check findings and criterion permalinks in its
summary. Its optional commit status points to that run.

## Record a handoff

Include the issue and parent URLs in the PR. Add a single fenced JSON block
with these fields (numbers below illustrate GitHub issue and comment IDs).

```factory-handoff
{"issue":2,"key":"engineering:contract:example:integration:validator","parent":1,
"parentKey":"engineering:contract:example:architecture:umbrella",
"milestone":"review","disposition":"keep-open","issueComment":7,"prComment":8,
"evidence":{}}
```

Post a top-level comment on each record. Put the following two lines in each,
using the current head and the other comment’s full canonical permalink. Edit
the first comment to add the second link after GitHub allocates its ID.

```text
factory-milestone: <milestone> <40-character-head>
<reciprocal-comment-url>
```

Under the issue’s `## Acceptance` heading, put one Markdown task per line.
Each evidence map key is the full lowercase SHA-256 of the trimmed UTF-8 task
text after the checkbox. Checkbox state is ignored. Rewording a criterion
requires fresh evidence. Unsupported layouts and missing evidence are reported.

- For an automated criterion, end its text with
  `<!-- workflow: repository-policy.yml -->` (using the applicable workflow
  filename). Include the marker in the digest. Supply the permalink of the
  successful Actions PR run for that workflow, PR, repository, head and base.
  Its native PR entry must identify the observed base ref and SHA.
- For a judgment criterion, supply a permalink to an authorized owner's issue
  decision comment or approved, current-head PR review. The decision must
  include a separate line for each accepted criterion in this form. The reporter
  matches its body and URL across REST and GraphQL and verifies the author and
  current editor. An edit with unknown authorship leaves the criterion unverified.

```text
factory-accept: <criterion-sha256> <head> <pr-url> <disposition>
```

Each criterion finding carries its digest and any supplied permalink, including
when the evidence read fails. On the default branch, a native closing link
conflicts with keep-open. The reporter checks every proposed commit message
across pages bound to the observed base and head. Incomplete coverage or a
possible closing reference leaves disposition unverified. This observation
precedes any edits to a future merge message.

The issue and PR comments and decision may be updated without a new commit.
Dispatch **GitHub governance report** on main for that PR after changing
evidence or after other checks finish. PR opens, edits, pushes and readiness
changes also trigger a fresh observation once the workflow exists on main.

## Interpret results

| Check | Required observation |
| --- | --- |
| Hierarchy | Work issue URL and stable key plus native parent URL and stable key |
| Association | PR-side closingIssuesReferences and issue-side closedByPullRequestsReferences, both paginated. A contradictory revision fails the check. A missing connection remains unknown |
| Reciprocity | Both comment identities, reciprocal links and identical milestone and head |
| Acceptance | Every current issue criterion mapped to qualifying evidence |
| Disposition | Open issue and merge-ready PR, compatible native closing set and a matching GitHub cross-reference closure decision |

A bare `Refs` leaves the native association unverified. Use `close-on-merge`
only for default-branch closure, and `keep-open` for partial work. If GitHub
cannot resolve the closure effect for the pair, disposition stays unverified.
The class of authorized roots has no parent requirement in the repository
procedure. This first workflow qualifies child-issue handoffs only.

Every check must pass for a success status. Contradictory evidence yields
failure. Incomplete evidence yields error unless another check already failed.
The workflow itself may complete successfully after publishing either result.
Use the named commit status, **Factory / GitHub governance**, to read the verdict.

## Qualification and promotion

Install the project with `uv sync --project github-governance --locked`. The
installed `factory-github-governance` command resolves CUE resources from its
distribution and works outside the checkout. CUE 0.16.1 must be on PATH.
`scripts/github_governance.py` forwards existing callers to the locked command.

Run `bash github-governance/tests/qualify-wheel.sh` to exercise the CLI, MCP
host protocol and focused suite in a clean wheel installation. CI compares
the generated handoff dataclass and projected pyproject.toml to CUE, then
retains the five-check report as a read-only PR workflow artifact.

The optional status is a snapshot. Before promoting, record live positive,
negative and inaccessible-evidence runs, same-head evidence edits and retries,
fork and shared-head behavior, publisher identity, and interaction with
required reviews and the other required checks. Verify invalidation after
issue, review and comment changes and test the required check in a staging
ruleset for circular merge-state dependencies. Record approval in the umbrella
before changing the target ruleset. Confirm actual merge and issue state
after an authorized integration.

## GitHub evidence surfaces

CUE defines the acquisition order by operation. Each report records the attempted
surface, operation, check and outcome. A conflicting object identity stops that
read. A transport failure or incomplete projection allows another configured
surface to supply the same observation.

| Operation | Programmatic surfaces |
| --- | --- |
| Current head and PR metadata | Git smart HTTP `ls-remote` for the PR ref, `gh pr view`, GitHub MCP `pull_request_read`, REST and `gh api` |
| Issue identity, criteria and inverse native PR links | GitHub MCP `issue_read`, REST and `gh api` |
| Parent, comments, review, workflow run and Git blob identity | GitHub REST via HTTPS or `gh api` |
| Native association, closure prediction, merge state and check rollup | GitHub GraphQL via HTTPS or `gh api graphql`; an exact issue-side MCP reference can corroborate the pair |

The default CLI uses the active github.com CLI login or `GH_TOKEN` where
available. The optional `FACTORY_GITHUB_MCP_TOKEN` enables the official
read-only GitHub MCP endpoint. In Actions, configure the dedicated
`FACTORY_GITHUB_MCP_READ_TOKEN` secret to enable that route. The other routes
work independently. Git ref availability supplies corroboration; a ref mismatch
invalidates the head. GitHub Actions REST supplies run evidence and the Checks
rollup supplies status evidence.

A host with a connected GitHub MCP account can invoke the adapter with
`--mcp-host`. The adapter writes one JSON object with `tool` and `arguments` per
line to stderr. Dispatch `issue_read` or `pull_request_read` with method `get`
on the selected account and return its standard MCP CallToolResult as a JSON
line on stdin. Stdout contains the final report. An embedded Python host can
pass the same callback to `GitHub(repo, routing, mcp=callback)`. A truncated
issue-side reference list cannot prove absence or establish closure behavior.

The read-only `qualify-governance-read-surfaces` CI job exercises each HTTPS
and gh route individually against the event PR and SHA. It tests candidate
adapter code without publication privileges. The reporting workflow publishes
the governance verdict using the trusted base revision.

## Non-interactive Codex review

The packaged [Codex review fragment](../../github-governance/src/factory_github_governance/contracts/codex_review.cue)
defines an advisory receipt for a full-PR review. Record the repository, PR,
head SHA, base branch and base SHA from the same GitHub PR read. Fetch the
commits and create a clean, detached worktree at the recorded head. From that
worktree, with `base_sha` set to the recorded full SHA, run:

```bash
git update-ref "refs/factory/review-base/$base_sha" "$base_sha" &&
codex review --base "refs/factory/review-base/$base_sha"
```

Record the actual argv, CLI version, checkout revisions and exit code. Save
the final review text in an authorized location and record its source and
SHA-256. Preserve each finding’s summary and any supplied priority, path and
line. Mark the conclusion unavailable if the final text is missing or cannot
be interpreted. Refresh the PR head, base ref and base SHA after the run.
The receipt reports a changed target or an incomplete run as `unverified`.
An empty findings list needs an explicit clean conclusion in the retained
output. Owner acceptance and same-SHA freshness have separate evidence requirements.

Validate a receipt from the checkout with:

```bash
cue export github-governance/src/factory_github_governance/contracts/*.cue \
  -d '#CodexReview' json: review-receipt.json
```
