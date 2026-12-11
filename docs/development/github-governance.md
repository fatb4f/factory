# GitHub governance reporting

The [CUE contract](../../.github/governance/contract.cue) defines the evidence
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
  successful Actions PR run for that workflow, PR, repository and head.
- For a judgment criterion, supply a permalink to an authorized owner's issue
  decision comment or approved, current-head PR review. The decision must
  include a separate line for each accepted criterion in this form.

```text
factory-accept: <criterion-sha256> <head> <pr-url> <disposition>
```

The issue and PR comments and decision may be updated without a new commit.
Dispatch **GitHub governance report** on main for that PR after changing
evidence or after other checks finish. PR opens, edits, pushes and readiness
changes also trigger a fresh observation once the workflow exists on main.

## Interpret results

| Check | Required observation |
| --- | --- |
| Hierarchy | Work issue URL and stable key plus native parent URL and stable key |
| Association | Work issue in the PR’s paginated GitHub closing-issue connection, including manual links |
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

Run `python3 -B scripts/test_github_governance.py -v` with Factory’s pinned CUE
on PATH. To reproduce the generated dataclass, use the provisioned Factory
code-generation environment and compare
`bash scripts/generate_github_handoff.sh` with `scripts/github_handoff_generated.py`.

The optional status is a snapshot. Before promoting, record live positive,
negative and inaccessible-evidence runs, same-head evidence edits and retries,
fork and shared-head behavior, publisher identity, and interaction with
required reviews and the other required checks. Verify invalidation after
issue, review and comment changes and test the required check in a staging
ruleset for circular merge-state dependencies. Record approval in the umbrella
before changing the target ruleset. Confirm actual merge and issue state
after an authorized integration.
