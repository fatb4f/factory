"""Evaluate repository governance using GitHub data and the trusted CUE policy."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from functools import cache
from pathlib import Path
from typing import Any, Callable, Literal, TypedDict
from github_evidence_surfaces import Conflict, EvidenceSurfaces, McpCall, Unavailable, host_call
from github_handoff_generated import Handoff

CONTRACT = Path(__file__).resolve().parents[1] / ".github/governance/contract.cue"
State = Literal["pass", "fail", "unverified"]
Object = dict[str, Any]


class Finding(TypedDict, total=False):
    state: State
    detail: str
    source: str
    surfaces: list[str]


def finding(state: State, detail: str, source: str = "") -> Finding:
    result: Finding = {"state": state, "detail": detail}
    if source:
        result["source"] = source
    return result


def cue(expression: str, data: Object | None = None) -> Object:
    command = ["cue", "export", str(CONTRACT)]
    if data is None:
        command.extend(["-e", expression])
    else:
        command.extend(["-d", expression, "json:", "-"])
    run = subprocess.run(command, input=json.dumps(data), text=True, capture_output=True)
    if run.returncode:
        raise ValueError(f"CUE rejected {expression}: {run.stderr[:240]}")
    return json.loads(run.stdout)


def declaration(body: str) -> Handoff:
    blocks = re.findall(r"(?ms)^```factory-handoff\r?\n(.+?)^```\s*$", body)
    if not blocks:
        raise Unavailable("PR body lacks a factory-handoff block")
    if len(blocks) != 1:
        raise Conflict("Ambiguous handoff blocks")
    try:
        return Handoff(**cue("#Handoff", json.loads(blocks[0])))
    except (ValueError, TypeError) as exc:
        raise Conflict("Invalid factory-handoff declaration") from exc


class GitHub:
    def __init__(self, repo: str, routing: Object | None = None, mcp: McpCall | None = None):
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError("Invalid repository")
        self.surfaces = EvidenceSurfaces(repo, routing or cue("policy.routing"), mcp)
        self.repo = repo
        self.web = f"https://github.com/{repo}"

    def request(self, path: str, data: Object | None = None) -> Object:
        return self.surfaces.read(path, data)

    def get(self, path: str) -> Object:
        return self.request(f"repos/{self.repo}/{path}")

    def only_governance_unstable(self, head: str, context: str) -> bool:
        # A previous optional governance status can itself cause UNSTABLE.
        # A truncated or missing rollup cannot establish exclusive causation.
        query = """query GovernanceRollup($owner:String!, $repo:String!, $oid:GitObjectID!) {
          repository(owner:$owner,name:$repo) { object(oid:$oid) { ... on Commit {
            statusCheckRollup { contexts(first:100) {
              pageInfo { hasNextPage }
              nodes {
                ... on StatusContext { context state creator { login } }
                ... on CheckRun { status conclusion }
              }
            } }
          } } }
        }"""
        owner, repo = self.repo.split("/")
        response = self.request(
            "graphql", {"query": query, "variables": {"owner": owner, "repo": repo, "oid": head}}
        )
        if response.get("errors"):
            raise Unavailable("GitHub status rollup unavailable")
        rollup = response["data"]["repository"]["object"]["statusCheckRollup"]["contexts"]
        if rollup["pageInfo"]["hasNextPage"]:
            raise Unavailable("Incomplete status rollup")
        own_failure = False
        for node in rollup["nodes"]:
            if "context" in node:
                if node["state"] == "SUCCESS":
                    continue
                if node["context"] == context and node["creator"]["login"] == "github-actions[bot]":
                    own_failure = True
                    continue
                return False
            if node["status"] != "COMPLETED" or node["conclusion"] not in ("SUCCESS", "NEUTRAL", "SKIPPED"):
                return False
        return own_failure

    def closure(self, issue: int, pr_url: str) -> bool:
        query = """query GovernanceClosure($owner:String!, $repo:String!, $issue:Int!, $after:String) {
          repository(owner:$owner,name:$repo) { issue(number:$issue) {
            timelineItems(itemTypes:[CROSS_REFERENCED_EVENT],first:100,after:$after) {
              nodes { ... on CrossReferencedEvent { willCloseTarget
                source { ... on PullRequest { url } } target { ... on Issue { url } }
              } }
              pageInfo { hasNextPage endCursor }
            }
          } }
        }"""
        owner, repo = self.repo.split("/")
        cursor = None
        seen: set[str] = set()
        values: set[bool] = set()
        while True:
            response = self.request(
                "graphql",
                {
                    "query": query,
                    "variables": {"owner": owner, "repo": repo, "issue": issue, "after": cursor},
                },
            )
            if response.get("errors"):
                raise Unavailable("Incomplete GitHub closure evidence")
            connection = response["data"]["repository"]["issue"]["timelineItems"]
            for event in connection["nodes"]:
                if (
                    event["source"].get("url") == pr_url
                    and event["target"].get("url") == f"{self.web}/issues/{issue}"
                    and isinstance(event["willCloseTarget"], bool)
                ):
                    values.add(event["willCloseTarget"])
            page = connection["pageInfo"]
            if not page["hasNextPage"]:
                break
            cursor = page["endCursor"]
            if not cursor or cursor in seen:
                raise Unavailable("Incomplete closure evidence pagination")
            seen.add(cursor)
        if len(values) != 1:
            raise Unavailable("No unambiguous native closure decision for this PR and issue")
        return values.pop()

    def links(self, number: int) -> tuple[Object, set[str]]:
        query = """query GovernanceAssociation($owner:String!, $repo:String!, $pr:Int!, $after:String) {
          repository(owner:$owner,name:$repo) { defaultBranchRef { name }
            pullRequest(number:$pr) { headRefOid baseRefName mergeStateStatus
              closingIssuesReferences(first:100, after:$after) {
                nodes { url } pageInfo { endCursor hasNextPage }
              }
            }
          }
        }"""
        owner, repo = self.repo.split("/")
        cursor = None
        seen: set[str] = set()
        links: set[str] = set()
        while True:
            response = self.request(
                "graphql",
                {
                    "query": query,
                    "variables": {"owner": owner, "repo": repo, "pr": number, "after": cursor},
                },
            )
            if response.get("errors"):
                raise Unavailable("GitHub GraphQL returned incomplete evidence")
            repository = response["data"]["repository"]
            pr = repository["pullRequest"]
            snapshot = {k: pr[k] for k in ("headRefOid", "baseRefName", "mergeStateStatus")}
            snapshot["default"] = repository["defaultBranchRef"]["name"]
            if cursor is None:
                first = snapshot
            elif snapshot != first:
                raise Unavailable("PR changed during pagination")
            connection = pr["closingIssuesReferences"]
            links.update(node["url"] for node in connection["nodes"])
            page = connection["pageInfo"]
            if not page["hasNextPage"]:
                return snapshot, links
            cursor = page["endCursor"]
            if not cursor or cursor in seen:
                raise Unavailable("Incomplete native association pagination")
            seen.add(cursor)


def markers(body: str, name: str) -> list[str]:
    return re.findall(rf"(?m)^{name}: ([^\r\n]+)\r?$", body)


def criteria(body: str) -> dict[str, str]:
    sections = re.findall(r"(?ims)^## Acceptance[ \t]*\r?\n(.*?)(?=^#{1,2} |\Z)", body)
    if len(sections) != 1:
        raise Unavailable("Issue requires one Acceptance section")
    values = {}
    for line in sections[0].splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"\s*[-*] \[[ xX]\] (.+)", line)
        if not match:
            raise Unavailable("Acceptance section contains unsupported criterion syntax")
        statement = match[1].strip()
        key = hashlib.sha256(statement.encode()).hexdigest()
        if key in values:
            raise Unavailable("Duplicate acceptance criterion")
        values[key] = statement
    if not values:
        raise Unavailable("No issue acceptance criteria")
    return values


def observe(fn: Callable[[], list[Finding]]) -> list[Finding]:
    try:
        return fn()
    except Conflict as exc:
        return [finding("fail", str(exc))]
    except Unavailable as exc:
        return [finding("unverified", str(exc))]
    except (AttributeError, KeyError, TypeError, IndexError) as exc:
        return [finding("unverified", f"Incomplete GitHub object ({type(exc).__name__})")]


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise Conflict(reason)


def evaluate(api: GitHub, number: int, head: str, policy: Object, *, verify_git: bool = False) -> Object:
    sources: set[str] = set()

    def memoized_read(fn):
        @cache
        def cached(*args):
            start = len(api.surfaces.receipts)
            value = fn(*args)
            return value, {r["surface"] for r in api.surfaces.receipts[start:] if r["result"] == "observed"}

        def read(*args):
            value, used = cached(*args)
            sources.update(used)
            return value

        return read

    get = memoized_read(api.get)
    native = memoized_read(lambda: api.links(number))
    pr_path = f"pulls/{number}"
    pr_url = f"{api.web}/pull/{number}"
    checks = {}

    def finish() -> Object:
        return cue(
            "#Report", {"head": head, "pr": number, "checks": checks, "acquisition": api.surfaces.receipts}
        )

    def all_checks(result: list[Finding]) -> Object:
        checks.update({name: {"findings": result} for name in policy["api"]})
        return finish()

    try:
        if verify_git:
            api.surfaces.git_head(number, head)
            if api.surfaces.receipts[-1]["result"] == "observed":
                sources.add("git-ls-remote")
        pr = get(pr_path)
        if pr["head"]["sha"] != head:
            raise Unavailable("Supplied head has been superseded")
        handoff = declaration(pr["body"] or "")
    except (Unavailable, Conflict, KeyError, TypeError) as exc:
        return all_checks([finding("fail" if isinstance(exc, Conflict) else "unverified", str(exc))])

    issue_path = f"issues/{handoff.issue}"
    issue_url = f"{api.web}/{issue_path}"
    stamp = f"factory-milestone: {handoff.milestone} {head}"
    issue_comment = f"{issue_url}#issuecomment-{handoff.issueComment}"
    pr_comment = f"{pr_url}#issuecomment-{handoff.prComment}"

    def hierarchy() -> list[Finding]:
        issue = get(issue_path)
        require("pull_request" not in issue and issue["html_url"] == issue_url, "Expected a work issue")
        require(markers(issue["body"], "factory-issue-key") == [handoff.key], "Work issue key mismatch")
        parent = get(f"{issue_path}/parent")
        require(
            parent["html_url"] == f"{api.web}/issues/{handoff.parent}"
            and markers(parent["body"], "factory-issue-key") == [handoff.parentKey],
            "Native parent mismatch",
        )
        return [finding("pass", "Native parent and both tracker keys match", parent["html_url"])]

    def link_data() -> tuple[Object, set[str]]:
        data, urls = native()
        if data["headRefOid"] != head or data["baseRefName"] != pr["base"]["ref"]:
            raise Unavailable("Native association snapshot is stale")
        return data, urls

    def association() -> list[Finding]:
        summary = get(issue_path).get("closed_by_pull_requests", {})
        refs = summary.get("references", [])
        inverse = any(ref.get("url") == pr_url for ref in refs)
        complete = isinstance(summary.get("total_count"), int) and summary["total_count"] == len(refs)
        try:
            _, urls = link_data()
        except Unavailable:
            if inverse:
                return [finding("pass", "Issue-side native PR reference confirmed", pr_url)]
            if complete:
                raise Unavailable("Issue-side native connection contains no matching PR")
            raise
        if (inverse and issue_url not in urls) or (complete and not inverse and issue_url in urls):
            raise Conflict("Issue-side and PR-side native association evidence disagree")
        if issue_url not in urls:
            raise Unavailable("No native association confirmed for the declared work issue")
        return [finding("pass", "Native PR association confirmed", issue_url)]

    def reciprocity() -> list[Finding]:
        for cid, url, reciprocal in [
            (handoff.issueComment, issue_comment, pr_comment),
            (handoff.prComment, pr_comment, issue_comment),
        ]:
            comment = get(f"issues/comments/{cid}")
            lines = comment["body"].splitlines()
            require(
                comment["html_url"] == url and lines.count(stamp) == 1 and reciprocal in lines,
                "Milestone, current head, comment identity or backlink mismatch",
            )
        return [
            finding("pass", "Reciprocal milestone comment verified", url)
            for url in (issue_comment, pr_comment)
        ]

    def criterion(key: str, statement: str) -> list[Finding]:
        url = handoff.evidence.get(key)
        if not url:
            raise Unavailable(f"Missing evidence for criterion {key}")
        workflow = re.search(r" <!-- workflow: ([a-zA-Z0-9_.-]+\.yml) -->$", statement)
        if workflow:
            run_id = re.fullmatch(re.escape(api.web) + r"/actions/runs/(\d+)", url)
            require(bool(run_id), f"Expected Actions evidence for {key}")
            run = get(f"actions/runs/{run_id[1]}")
            workflow_path = f".github/workflows/{workflow[1]}"
            require(
                run["html_url"] == url
                and run["repository"]["full_name"] == api.repo
                and run["head_sha"] == head
                and run["event"] == "pull_request"
                and run["path"] == workflow_path,
                f"Workflow identity or revision mismatch for {key}",
            )
            if not run["pull_requests"]:
                raise Unavailable(f"Run has no native PR association for {key}")
            require(
                any(p["number"] == number for p in run["pull_requests"]),
                f"Workflow ran for a different PR for {key}",
            )
            base_blob = get(f"contents/{workflow_path}?ref={pr['base']['sha']}")
            head_blob = get(f"contents/{workflow_path}?ref={head}")
            require(
                base_blob["type"] == head_blob["type"] == "file" and base_blob["sha"] == head_blob["sha"],
                f"Workflow definition differs from the base for {key}",
            )
            if run["status"] != "completed":
                raise Unavailable(f"Workflow pending for {key}")
            require(run["conclusion"] == "success", f"Workflow failed for {key}")
        else:
            review = re.fullmatch(re.escape(pr_url) + r"#pullrequestreview-(\d+)", url)
            comment = re.fullmatch(re.escape(issue_url) + r"#issuecomment-(\d+)", url)
            if review:
                decision = get(f"{pr_path}/reviews/{review[1]}")
                require(
                    decision["state"] == "APPROVED" and decision["commit_id"] == head,
                    f"Review does not approve this head for {key}",
                )
            elif comment:
                decision = get(f"issues/comments/{comment[1]}")
            else:
                raise Conflict(f"Expected an issue decision or PR review permalink for {key}")
            marker = f"factory-accept: {key} {head} {pr_url} {handoff.disposition}"
            require(
                decision["html_url"] == url
                and decision["user"]["type"] == "User"
                and decision["user"]["login"] in policy["decisionLogins"]
                and marker in decision["body"].splitlines(),
                f"Missing authorized decision for {key}",
            )
        return [finding("pass", f"Verified criterion {key}", url)]

    def acceptance() -> list[Finding]:
        expected = criteria(get(issue_path)["body"])
        findings = []
        if handoff.evidence.keys() - expected.keys():
            findings.append(finding("fail", "Evidence references superseded or unknown criteria"))
        for key, statement in expected.items():
            findings.extend(observe(lambda: criterion(key, statement)))
        return findings

    def disposition() -> list[Finding]:
        require(
            pr["state"] == "open" and not pr["draft"] and get(issue_path)["state"] == "open",
            "Merge requires an open, ready PR and an open work issue",
        )
        data, urls = link_data()
        if data["mergeStateStatus"] == "UNKNOWN":
            raise Unavailable("GitHub has not determined merge eligibility")
        merge_state = data["mergeStateStatus"]
        eligible = merge_state == "CLEAN" or (
            merge_state == "UNSTABLE" and api.only_governance_unstable(head, policy["statusContext"])
        )
        require(eligible, f"GitHub merge state is {merge_state}")
        if handoff.disposition == "close-on-merge":
            require(
                data["baseRefName"] == data["default"] and urls == {issue_url},
                "Closure requires the default branch and exactly the intended native closing issue",
            )
        elif urls - {issue_url}:
            raise Conflict("Additional native closing issues require review")
        closes = api.closure(handoff.issue, pr_url)
        require(
            closes == (handoff.disposition == "close-on-merge"),
            "GitHub closure evidence contradicts intended disposition",
        )
        return [finding("pass", f"Eligible for {handoff.disposition} at the observed head", pr_url)]

    methods = dict(
        hierarchy=hierarchy,
        association=association,
        reciprocity=reciprocity,
        acceptance=acceptance,
        disposition=disposition,
    )
    handoff_sources = sources.copy()
    for name in policy["api"]:
        api.surfaces.scope = name
        sources.clear()
        sources.update(handoff_sources)
        start = len(api.surfaces.receipts)
        findings = observe(methods[name])
        sources.update(r["surface"] for r in api.surfaces.receipts[start:] if r["result"] == "observed")
        for entry in findings:
            entry["surfaces"] = sorted(sources)
        checks[name] = {"findings": findings}
    api.surfaces.scope = "head-readback"
    try:
        current = api.get(pr_path)
        if any(current[k] != pr[k] for k in ("head", "body", "base", "state", "draft")):
            raise Unavailable("PR changed during evidence collection")
    except Conflict as exc:
        return all_checks([finding("fail", str(exc))])
    except (Unavailable, KeyError) as exc:
        return all_checks([finding("unverified", str(exc))])
    return finish()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument(
        "--mcp-host", action="store_true", help="Dispatch MCP reads over stderr/stdin JSON lines"
    )
    args = parser.parse_args()
    if args.pr < 1 or not re.fullmatch("[a-f0-9]{40}", args.head):
        parser.error("Expected a positive PR number and a full head SHA")
    policy = cue("policy")
    api = GitHub(args.repo, policy["routing"], host_call if args.mcp_host else None)
    report = evaluate(api, args.pr, args.head, policy, verify_git=True)
    json.dump(report, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
