"""Inspect an admin PR. No status, review, acceptance or tracker writes."""

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from .generated import (
    ADMIN_ISSUE_KEY,
    ADMIN_LABELS,
    CODEX_LOGIN,
    OWNER_ID,
    REPOSITORY,
    REQUIRED_WORKFLOWS,
)

Object = dict[str, Any]
WEB = f"https://github.com/{REPOSITORY}"
API = f"https://api.github.com/repos/{REPOSITORY}"


def _unique(items: list[tuple[str, Any]]) -> Object:
    data = dict(items)
    if len(items) != len(data):
        raise ValueError("duplicate evidence field")
    return data


def _get(endpoint: str) -> Any:
    try:
        raw = subprocess.check_output(
            ["gh", "api", "--hostname", "github.com", "--method", "GET",
             f"repos/{REPOSITORY}/{endpoint}"],
            stderr=subprocess.DEVNULL, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("GitHub read failed. Check gh auth and read access.") from exc
    return json.loads(raw, object_pairs_hook=_unique)


def _pages(endpoint: str, *, actions: bool = False) -> list[Object]:
    rows = []
    separator = "&" if "?" in endpoint else "?"
    for page in range(1, 11):
        reply = _get(f"{endpoint}{separator}per_page=100&page={page}")
        items = reply["workflow_runs"] if actions else reply
        if not isinstance(items, list):
            raise TypeError("unexpected GitHub page")
        rows.extend(items)
        if len(items) < 100:
            if actions and len(rows) != reply["total_count"]:
                raise ValueError("incomplete workflow history")
            return rows
    raise ValueError("incomplete GitHub evidence at pagination limit")


def _live(pr: int, issue: int) -> Object:
    path = f"pulls/{pr}"
    before = _get(path)
    sha = before["head"]["sha"]
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("invalid PR head")
    data = {
        "pr": before, "issue": _get(f"issues/{issue}"),
        "reviews": _pages(f"{path}/reviews"),
        "runs": _pages(f"actions/runs?event=pull_request&head_sha={sha}", actions=True),
    }
    after = _get(path)
    if any(before[k] != after[k] for k in ("head", "base", "body", "state", "draft")):
        raise ValueError("PR changed during inspection. Refresh evidence.")
    return data


def _workflow(runs: list[Object], path: str, pr: Object) -> str:
    # A newer failed or unbound run cannot be masked by an older green run.
    matches = [r for r in runs if r["path"] == path and r["event"] == "pull_request"
               and r["repository"]["full_name"] == REPOSITORY
               and r["head_sha"] == pr["head"]["sha"]]
    if not matches:
        return "missing"
    latest = max((r["run_number"], r["run_attempt"]) for r in matches)
    candidates = [r for r in matches if (r["run_number"], r["run_attempt"]) == latest]
    if len(candidates) != 1:
        return "unverified"
    run = candidates[0]
    if not any(link["number"] == pr["number"] and link["head"]["sha"] == pr["head"]["sha"]
               and link["base"]["ref"] == "main" and link["base"]["sha"] == pr["base"]["sha"]
               for link in run["pull_requests"]):
        return "unverified"
    if run["status"] != "completed":
        return "pending"
    return run["conclusion"] or "unknown"


def _review(reviews: list[Object], pr: Object, *, codex: bool) -> str:
    states = set()
    login = CODEX_LOGIN if codex else REPOSITORY.split("/")[0]
    for row in reviews:
        actor = row.get("user") or {}
        if actor.get("login") != login or row["commit_id"] != pr["head"]["sha"]:
            continue
        if row["pull_request_url"] != pr["url"] or actor["type"] != ("Bot" if codex else "User"):
            return "unverified"
        if not codex and actor["id"] != OWNER_ID:
            return "unverified"
        if row["state"] in ("APPROVED", "CHANGES_REQUESTED", "COMMENTED"):
            states.add(row["state"])
    if {"APPROVED", "CHANGES_REQUESTED"} <= states:
        return "conflict"
    if "CHANGES_REQUESTED" in states:
        return "changes-requested"
    if "COMMENTED" in states:
        return "inspect-comments"
    if "APPROVED" in states:
        return "unverified" if not codex and pr["user"]["id"] == OWNER_ID else "approved"
    return "missing"


def _intent(body: str, issue: int, key: str) -> str:
    """Read declared intent only. A textual reference cannot prove native closure."""
    links = re.findall(
        rf"(?i)\b(refs?|clos(?:e[sd]?|ing)|fix(?:es|ed)?|resolves?)\s+"
        rf"(?:#|{re.escape(REPOSITORY)}#|{re.escape(WEB)}/issues/){issue}\b", body)
    values = {"keep-open" if s.lower().startswith("ref") else "close-on-merge" for s in links}
    blocks = re.findall(r"(?ms)^```factory-handoff\r?\n(.*?)^```", body)
    if len(blocks) > 1 or len(blocks) != body.count("```factory-handoff"):
        return "conflict"
    for block in blocks:
        handoff = json.loads(block, object_pairs_hook=_unique)
        if handoff["issue"] != issue or handoff["key"] != key:
            raise ValueError("handoff identity mismatch")
        values.add(handoff["disposition"])
    if len(values) > 1:
        return "conflict"
    return values.pop() if values and values <= {"keep-open", "close-on-merge"} else "unknown"


def inspect(args: argparse.Namespace) -> Object:
    if args.pr == args.issue or min(args.pr, args.issue) < 1 or not re.fullmatch(
        r"(engineering|evidence):[a-z0-9][a-z0-9._:/-]*", args.key
    ):
        raise ValueError("expected positive identifiers and a stable tracker key")
    try:
        data = (json.loads(args.fixture.read_bytes(), object_pairs_hook=_unique)
                if args.fixture else _live(args.pr, args.issue))
        issue, pr = data["issue"], data["pr"]
        keys = re.findall(r"(?m)^factory-issue-key:[ \t]*(.*?)[ \t]*\r?$", issue["body"])
        body = pr["body"] or ""
        if (keys != [args.key] or "pull_request" in issue
                or issue["url"] != f"{API}/issues/{args.issue}" or issue["number"] != args.issue
                or pr["url"] != f"{API}/pulls/{args.pr}" or pr["number"] != args.pr
                or pr["base"]["ref"] != "main" or pr["base"]["repo"]["full_name"] != REPOSITORY
                or pr["head"]["sha"] == pr["base"]["sha"]
                or not all(re.fullmatch("[0-9a-f]{40}", pr[k]["sha"]) for k in ("base", "head"))):
            raise ValueError("issue key, repository or revision mismatch")
        if not isinstance(data["runs"], list) or not isinstance(data["reviews"], list):
            raise TypeError("incomplete run or review evidence")
        actions = []
        if args.key not in re.findall(r"(?:engineering|evidence):[a-z0-9._:/-]+", body):
            actions.append("Include the exact issue key in the PR.")
        labels = None
        if args.key == ADMIN_ISSUE_KEY:
            current = {label["name"] for label in issue["labels"]}
            managed = {label for label in current if label == "factory" or label.startswith(
                ("origin:", "entity:", "state:", "priority:", "work:"))}
            desired = set(ADMIN_LABELS)
            labels = {"add": sorted(desired - current), "remove": sorted(managed - desired)}
            if any(labels.values()):
                actions.append("Reconcile managed issue labels.")
        milestone = (issue.get("milestone") or {}).get("title")
        if args.milestone and args.milestone != milestone:
            actions.append("Reconcile the issue milestone.")
        intent = _intent(body, args.issue, args.key)
        if intent in ("unknown", "conflict"):
            actions.append("Resolve the PR's issue disposition.")
        if issue["state"] != "open" or pr["state"] != "open" or pr["draft"]:
            actions.append("Inspect issue and PR lifecycle state.")
        ci = {path: _workflow(data["runs"], path, pr) for path in REQUIRED_WORKFLOWS}
        if any(state != "success" for state in ci.values()):
            actions.append("Check missing or unsuccessful CI for this PR head and base.")
        codex = _review(data["reviews"], pr, codex=True)
        owner = _review(data["reviews"], pr, codex=False)
        if codex != "approved":
            actions.append("Obtain or inspect advisory Codex review at this head.")
        if owner != "approved":
            actions.append("Verify owner acceptance separately, including any conflicts.")
        return {"source": "fixture" if args.fixture else "github", "head": pr["head"]["sha"],
                "base": pr["base"]["sha"], "issue": args.issue, "pr": args.pr,
                "key": args.key, "managedLabelPlan": labels, "milestone": milestone, "intent": intent, "ci": ci,
                "codexReview": codex, "ownerReview": owner, "actions": actions}
    except (AttributeError, TypeError, KeyError, OSError) as exc:
        raise ValueError("unavailable or incomplete GitHub evidence") from exc


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("github", help="inspect admin PR evidence (read-only)")
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--key", required=True, help="expected factory-issue-key")
    parser.add_argument("--milestone", help="expected optional GitHub issue milestone title")
    parser.add_argument("--fixture", type=Path, help="local JSON with pr, issue, reviews and runs")
    parser.set_defaults(handler=inspect)
