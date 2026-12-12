"""Evaluate repository governance using GitHub data and the trusted CUE policy."""

from __future__ import annotations

import os
import hashlib
import json
import re
import subprocess
from functools import cache
from pathlib import Path
from typing import Any, Callable, Literal, TypedDict
from . import gh, git, graphql, rest
from . import mcp as mcp_transport
from .transport import Conflict, McpCall, Unavailable
from .handoff_generated import Handoff

CONTRACT_DIR = Path(__file__).resolve().parent / "contracts"
State = Literal["pass", "fail", "unverified"]
Object = dict[str, Any]


class Finding(TypedDict, total=False):
    state: State
    detail: str
    source: str
    criterion: str
    surfaces: list[str]


def finding(state: State, detail: str, source: str = "") -> Finding:
    result: Finding = {"state": state, "detail": detail}
    if source:
        result["source"] = source
    return result


def cue(expression: str, data: Object | None = None) -> Object:
    command = ["cue", "export", *map(str, sorted(CONTRACT_DIR.glob("*.cue")))]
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


class EvidenceSurfaces:
    def __init__(self, repo: str, routing: Object, mcp: McpCall | None = None):
        self.repo = repo
        self.routing = routing
        token = os.environ.get("FACTORY_GITHUB_MCP_TOKEN")
        self.mcp = mcp or (mcp_transport.RemoteMcp(token) if token else None)
        self.receipts: list[Object] = []
        self.scope = "handoff"
        self.readers = {
            "gh-pr-view": lambda op, path, data, n: gh.pr_view(self.repo, n),
            "gh-api-rest": lambda op, path, data, n: gh.api(path, None),
            "gh-api-graphql": lambda op, path, data, n: gh.api("graphql", data),
            "github-rest": lambda op, path, data, n: rest.read(path),
            "github-graphql": lambda op, path, data, n: graphql.read(data),
            "github-mcp": lambda op, path, data, n: mcp_transport.get(
                self.repo, self.mcp, "issue_read" if op == "issue" else "pull_request_read", n
            ),
        }
        declared = {surface: ops for module in cue("modules").values() for surface, ops in module.items()}
        if set(declared) != self.readers.keys() | {"git-ls-remote"} or any(
            surface not in self.readers or operation not in declared[surface]
            for operation, routes in routing.items()
            for surface in routes
        ):
            raise ValueError("CUE surface declarations and Python routes disagree")

    def git_head(self, number: int, head: str) -> None:
        receipt = {
            "scope": self.scope,
            "operation": f"refs/pull/{number}/head",
            "surface": "git-ls-remote",
            "result": "unavailable",
        }
        self.receipts.append(receipt)
        try:
            git.verify(self.repo, number, head)
        except Unavailable as exc:
            receipt["detail"] = str(exc)
            return
        except Conflict:
            receipt["result"] = "conflict"
            raise
        receipt["result"] = "observed"

    def read(self, path: str, data: Object | None, guard: Callable[[Object], None] | None = None) -> Object:
        suffix = path.removeprefix(f"repos/{self.repo}/")
        match = re.fullmatch(r"(issues|pulls)/(\d+)", suffix)
        operation = "graphql" if path == "graphql" else "rest"
        if match:
            operation = "issue" if match[1] == "issues" else "pr"
        label = suffix
        if data and path == "graphql":
            query = re.match(r"query (\w+)\(", data.get("query", ""))
            if query:
                label = f"graphql/{query[1]}"
        for surface in self.routing[operation]:
            receipt = {
                "scope": self.scope,
                "operation": label,
                "surface": surface,
                "result": "unavailable",
            }
            self.receipts.append(receipt)
            try:
                obj = self.readers[surface](operation, path, data, int(match[2]) if match else None)
                if guard and isinstance(obj, dict):
                    guard(obj)
                if not isinstance(obj, dict) or (
                    operation == "graphql"
                    and (
                        obj.get("errors") or not isinstance((obj.get("data") or {}).get("repository"), dict)
                    )
                ):
                    raise Unavailable("Partial API response")
                if match:
                    expected = "issues" if operation == "issue" else "pull"
                    if not obj.get("html_url"):
                        raise Unavailable("Projection omitted identity")
                    if obj.get("html_url") != f"https://github.com/{self.repo}/{expected}/{match[2]}":
                        raise Conflict("Returned object identity mismatch")
                    if operation == "pr":
                        if (
                            not isinstance(obj["draft"], bool)
                            or not isinstance(obj["base"]["ref"], str)
                            or not all(
                                re.fullmatch("[0-9a-f]{40}", obj[k]["sha"]) for k in ("head", "base")
                            )
                        ):
                            raise Unavailable("Incomplete PR revision or readiness")
                        # Canonicalize fields across REST, MCP and gh before revision comparisons.
                        obj = {
                            "head": {"sha": obj["head"]["sha"]},
                            "base": {"ref": obj["base"]["ref"], "sha": obj["base"]["sha"]},
                            "body": obj["body"],
                            "draft": obj["draft"],
                            "state": obj["state"].lower(),
                        }
                    else:
                        if not isinstance(obj["body"], str) or not isinstance(obj["state"], str):
                            raise Unavailable("Incomplete issue projection")
                        obj["state"] = obj["state"].lower()
                receipt["result"] = "observed"
                return obj
            except Conflict:
                receipt["result"] = "conflict"
                raise
            except (Unavailable, TypeError, AttributeError, KeyError, ValueError) as exc:
                receipt["detail"] = str(exc) if isinstance(exc, Unavailable) else "Incomplete projection"
        raise Unavailable(f"No configured surface returned complete {operation} evidence")


class GitHub:
    def __init__(self, repo: str, routing: Object | None = None, mcp: McpCall | None = None):
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError("Invalid repository")
        self.surfaces = EvidenceSurfaces(repo, routing or cue("policy.routing"), mcp)
        self.repo = repo
        self.web = f"https://github.com/{repo}"

    def request(
        self, path: str, data: Object | None = None, *, guard: Callable[[Object], None] | None = None
    ) -> Object:
        return self.surfaces.read(path, data, guard)

    def get(self, path: str) -> Object:
        return self.request(f"repos/{self.repo}/{path}")

    def only_governance_unstable(self, head: str, context: str) -> bool:
        # A previous optional governance status can itself cause UNSTABLE.
        # A truncated or missing rollup cannot establish exclusive causation.
        query = graphql.ROLLUP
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

    def verify_decision_author(self, decision: Object, logins: list[str]) -> None:
        owner, repo = self.repo.split("/")
        result = self.request(
            "graphql",
            {
                "query": graphql.DECISION,
                "variables": {"owner": owner, "repo": repo, "id": decision["node_id"]},
            },
        )
        node = result["data"]["node"]
        if node["url"] != decision["html_url"] or node["body"] != decision["body"]:
            raise Unavailable("Decision changed between reads")
        author = node["author"]
        require(
            author["__typename"] == "User" and author["login"] in logins, "Unauthorized decision author"
        )
        editor = node["editor"]
        if editor is None:
            if node["lastEditedAt"] is not None:
                raise Unavailable("Current decision editor unavailable")
        else:
            require(
                editor["__typename"] == "User" and editor["login"] in logins,
                "Current decision text was edited by an unauthorized account",
            )

    def verify_commit_messages(self, number: int, pr: Object) -> None:
        owner, repo = self.repo.split("/")
        cursor = None
        seen_cursors: set[str] = set()
        commits: set[str] = set()
        total = None
        while True:
            result = self.request(
                "graphql",
                {
                    "query": graphql.COMMITS,
                    "variables": {"owner": owner, "repo": repo, "pr": number, "after": cursor},
                },
            )
            snapshot = result["data"]["repository"]["pullRequest"]
            require(
                (snapshot["headRefOid"], snapshot["baseRefOid"], snapshot["baseRefName"])
                == (pr["head"]["sha"], pr["base"]["sha"], pr["base"]["ref"]),
                "Commit inventory revision mismatch",
            )
            connection = snapshot["commits"]
            count = connection["totalCount"]
            if type(count) is not int or count < 1 or (total is not None and total != count):
                raise Unavailable("Incomplete or changing commit inventory")
            total = count
            for item in connection["nodes"]:
                commit = item["commit"]
                oid, message = commit["oid"], commit["message"]
                if not re.fullmatch("[0-9a-f]{40}", oid) or oid in commits or not isinstance(message, str):
                    raise Unavailable("Incomplete or duplicate commit evidence")
                commits.add(oid)
                if re.search(r"\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\b", message, re.I) and re.search(
                    r"#\d+|/issues/\d+|\bGH-\d+", message, re.I
                ):
                    raise Unavailable(f"Potential issue closure in commit {oid} requires reconciliation")
            page = connection["pageInfo"]
            if page["hasNextPage"] is False:
                if len(commits) != total or pr["head"]["sha"] not in commits:
                    raise Unavailable("Commit inventory does not cover the PR through its head")
                return
            cursor = page["endCursor"]
            if (
                page["hasNextPage"] is not True
                or not isinstance(cursor, str)
                or not cursor
                or cursor in seen_cursors
            ):
                raise Unavailable("Incomplete commit pagination")
            seen_cursors.add(cursor)

    def closure(self, issue: int, pr_url: str) -> bool:
        query = graphql.CLOSURE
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

    def links(self, number: int, expected: tuple[str, str] | None = None) -> tuple[Object, set[str]]:
        pr_url = f"{self.web}/pull/{number}"
        query = graphql.ASSOCIATION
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
                guard=lambda page: verify_native_revision(page, pr_url, expected),
            )
            if response.get("errors"):
                raise Unavailable("GitHub GraphQL returned incomplete evidence")
            repository = response["data"]["repository"]
            pr = repository.get("pullRequest")
            if not isinstance(pr, dict) or not all(
                pr.get(k) for k in ("headRefOid", "baseRefName", "mergeStateStatus")
            ):
                raise Unavailable("Missing PR-side native metadata")
            snapshot = {k: pr[k] for k in ("headRefOid", "baseRefName", "mergeStateStatus")}
            snapshot["default"] = repository["defaultBranchRef"]["name"]
            if expected and (snapshot["headRefOid"], snapshot["baseRefName"]) != expected:
                raise Conflict("Native PR connection observed a different head or base")
            if cursor is None:
                first = snapshot
            elif snapshot != first:
                raise Conflict("PR changed during pagination")
            nodes, cursor = connection_page(pr.get("closingIssuesReferences"), seen)
            links.update(node["url"] for node in nodes)
            if cursor is None:
                return snapshot, links

    def inverse_link(self, issue: int, pr_url: str, expected: tuple[str, str]) -> bool:
        query = graphql.INVERSE
        owner, repo = self.repo.split("/")
        cursor = None
        seen: set[str] = set()
        found = False
        while True:
            result = self.request(
                "graphql",
                {
                    "query": query,
                    "variables": {"owner": owner, "repo": repo, "issue": issue, "after": cursor},
                },
                guard=lambda page: verify_native_revision(page, pr_url, expected),
            )
            obj = (result.get("data", {}).get("repository") or {}).get("issue")
            if result.get("errors") or not isinstance(obj, dict):
                raise Unavailable("Issue-side native connection unavailable")
            if not obj.get("url"):
                raise Unavailable("Inverse connection issue identity unavailable")
            require(obj.get("url") == f"{self.web}/issues/{issue}", "Inverse connection issue mismatch")
            nodes, cursor = connection_page(obj.get("closedByPullRequestsReferences"), seen)
            for node in nodes:
                if node["url"] == pr_url:
                    if not node.get("headRefOid") or not node.get("baseRefName"):
                        raise Unavailable("Inverse PR revision unavailable")
                    require(
                        (node["headRefOid"], node["baseRefName"]) == expected,
                        "Inverse connection observed a different PR head or base",
                    )
                    found = True
            if cursor is None:
                return found


def verify_native_revision(page: Object, pr_url: str, expected: tuple[str, str] | None) -> None:
    """Preserve an observed revision conflict even if another GraphQL field errored."""
    if expected is None:
        return
    repo = (page.get("data") or {}).get("repository") or {}
    nodes = [repo.get("pullRequest")]
    connection = (repo.get("issue") or {}).get("closedByPullRequestsReferences") or {}
    nodes.extend(n for n in connection.get("nodes") or [] if isinstance(n, dict) and n.get("url") == pr_url)
    for node in nodes:
        if isinstance(node, dict):
            for field, wanted in zip(("headRefOid", "baseRefName"), expected):
                if isinstance(node.get(field), str) and node[field] != wanted:
                    raise Conflict(f"Native connection observed a different PR {field}")


def connection_page(connection: Object | None, seen: set[str]) -> tuple[list[Object], str | None]:
    if not isinstance(connection, dict) or not isinstance(connection.get("nodes"), list):
        raise Unavailable("Missing native connection")
    nodes = connection["nodes"]
    if any(not isinstance(n, dict) or not isinstance(n.get("url"), str) for n in nodes):
        raise Unavailable("Incomplete native connection nodes")
    page = connection.get("pageInfo") or {}
    if not isinstance(page.get("hasNextPage"), bool):
        raise Unavailable("Incomplete native connection page info")
    if not page["hasNextPage"]:
        return nodes, None
    cursor = page.get("endCursor")
    if not isinstance(cursor, str) or not cursor or cursor in seen:
        raise Unavailable("Incomplete native association pagination")
    seen.add(cursor)
    return nodes, cursor


def projected_inverse(issue: Object, pr_url: str) -> bool | None:
    summary = issue.get("closed_by_pull_requests")
    if not isinstance(summary, dict) or not isinstance(summary.get("references"), list):
        return None
    refs = summary["references"]
    if any(not isinstance(r, dict) or not r.get("url") for r in refs):
        return None
    if any(r["url"] == pr_url for r in refs):
        return True
    return (
        False if type(summary.get("total_count")) is int and summary["total_count"] == len(refs) else None
    )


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
    native = memoized_read(api.links)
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
        missing = []
        for label, url in (("work issue", issue_url), ("parent", parent["html_url"])):
            if not re.search(
                r"(?<![^\s(<])" + re.escape(url) + r"(?=[)>\s]|[.,;:!?](?:\s|$)|$)", pr["body"]
            ):
                missing.append(f"{label} URL {url}")
        require(not missing, "PR body is missing " + " and ".join(missing))
        return [finding("pass", "Native parent and both tracker keys match", parent["html_url"])]

    def link_data() -> tuple[Object, set[str]]:
        data, urls = native(number, (head, pr["base"]["ref"]))
        if data["headRefOid"] != head or data["baseRefName"] != pr["base"]["ref"]:
            raise Conflict("Native association observed a different PR head or base")
        return data, urls

    def association() -> list[Finding]:
        evidence: dict[str, bool] = {}
        try:
            _, urls = link_data()
            evidence["PR connection"] = issue_url in urls
        except Unavailable:
            pass
        try:
            evidence["issue connection"] = api.inverse_link(
                handoff.issue, pr_url, (head, pr["base"]["ref"])
            )
        except Unavailable:
            pass
        try:
            projection = projected_inverse(get(issue_path), pr_url)
        except Unavailable:
            projection = None
        if projection is not None:
            evidence["issue projection"] = projection
        state = cue("#Association", {"observations": evidence})["state"]
        if state == "fail":
            raise Conflict("Issue-side and PR-side native association evidence disagree")
        if state == "unverified":
            if evidence:
                raise Unavailable("No matching native association in " + ", ".join(evidence))
            raise Unavailable("Neither native connection supplied association evidence")
        return [finding("pass", "Native association confirmed by " + ", ".join(evidence), issue_url)]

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
            entries = [p for p in run["pull_requests"] if p["number"] == number]
            require(bool(entries), f"Workflow ran for a different PR for {key}")
            if len(entries) != 1:
                raise Unavailable("Ambiguous workflow PR association")
            base = entries[0].get("base") or {}
            if not base.get("ref") or not base.get("sha"):
                raise Unavailable("Workflow run lacks tested base ref or SHA")
            require(
                (base["ref"], base["sha"]) == (pr["base"]["ref"], pr["base"]["sha"]),
                "Workflow tested a different base ref or SHA",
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
            api.verify_decision_author(decision, policy["decisionLogins"])
        return [finding("pass", f"Verified criterion {key}", url)]

    def acceptance() -> list[Finding]:
        expected = criteria(get(issue_path)["body"])
        findings = []
        for key in sorted(handoff.evidence.keys() - expected.keys()):
            item = finding("fail", "Superseded or unknown criterion", handoff.evidence[key])
            item["criterion"] = key
            findings.append(item)
        for key, statement in expected.items():
            for item in observe(lambda: criterion(key, statement)):
                item["criterion"] = key
                if key in handoff.evidence:
                    item["source"] = handoff.evidence[key]
                findings.append(item)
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
        elif data["baseRefName"] == data["default"] and urls:
            raise Conflict("Default-branch closing link conflicts with keep-open intent")
        elif urls - {issue_url}:
            raise Conflict("Additional native closing issues require review")
        closes = api.closure(handoff.issue, pr_url)
        require(
            closes == (handoff.disposition == "close-on-merge"),
            "GitHub closure evidence contradicts intended disposition",
        )
        if data["baseRefName"] == data["default"]:
            api.verify_commit_messages(number, pr)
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
