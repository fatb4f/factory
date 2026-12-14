"""Read-only Monitoring handoff. Run from a Factory task worktree with gh and CUE."""

import argparse
import json
import os
import re
import socket
import subprocess

PACKAGE = "./monitoring/governance"


def read(*args):
    return subprocess.check_output(args, text=True, timeout=60).strip()


def github(repository, path, *, pages=False):
    options = ["--paginate", "--slurp"] if pages else []
    return json.loads(read("gh", "api", *options, f"repos/{repository}/{path}"))


def project(public, binding=None):
    """Validate the entire private join in memory. Never emit private diagnostics."""
    private = binding is not None
    value = {"public": public, "private": {"binding": binding}} if private else public
    schema = "#Session" if private else "#Handoff"
    result = subprocess.run(
        ["cue", "export", PACKAGE, "json:", "-", "-d", schema],
        input=json.dumps(value), text=True, capture_output=True, timeout=30,
    )
    if result.returncode:
        if private:
            raise ValueError("invalid private session binding")
        raise ValueError(result.stderr.strip())
    obj = json.loads(result.stdout)
    return obj["public"] if private else obj


def issue_ref(issue):
    body = issue["body"].splitlines()
    keys = [s.removeprefix("factory-issue-key: ").strip() for s in body
            if s.startswith("factory-issue-key: ")]
    if len(keys) != 1 or "pull_request" in issue:
        raise ValueError("expected one Factory issue key")
    parts = keys[0].split(":")
    if len(parts) != 5 or parts[0] != "engineering":
        raise ValueError("expected a keyed engineering issue")
    for label, expected in (("schema", "factory.tracker/v1"), ("origin", "engineering-intent"),
                            ("entity-kind", parts[1]), ("entity-id", parts[2])):
        prefix = "factory-" + label + ":"
        if [s[len(prefix):].strip() for s in body if s.startswith(prefix)] != [expected]:
            raise ValueError(f"inconsistent tracker {label}")
    return {"number": issue["number"], "key": keys[0]}


def lineage(policy, number, key):
    repo = policy["repository"]
    child = issue_ref(github(repo, f"issues/{number}"))
    if child != {"number": number, "key": key}:
        raise ValueError("issue does not match the selected key")
    parents = []
    seen = {number}
    while True:
        raw = github(repo, f"issues/{number}/parent")
        parent = issue_ref(raw)
        number = parent["number"]
        if raw["html_url"] != f"https://github.com/{repo}/issues/{number}" or number in seen:
            raise ValueError("foreign or cyclic issue hierarchy")
        parents.append(parent)
        if parent["key"] == policy["rootKey"]:
            return child, parents
        seen.add(number)


def workflows(policy, pr, runs):
    """Only the newest observed PR run per selected workflow at this exact pair."""
    head, base = pr["head"]["sha"], pr["base"]["sha"]
    results = {}
    for run in sorted(runs, key=lambda r: r["id"]):
        name = run["path"].removeprefix(".github/workflows/")
        if run["path"] != f".github/workflows/{name}" or name not in policy["workflows"] or run["event"] != "pull_request":
            continue
        if run["head_sha"] != head or not any(
            link["number"] == pr["number"] and link["head"]["sha"] == head
            and link["base"]["sha"] == base and link["base"]["ref"] == policy["base"]
            for link in run["pull_requests"]
        ):
            continue
        result = "pending"
        if run["status"] == "completed":
            result = "success" if run["conclusion"] == "success" else "failed"
        results[name] = dict(runID=run["id"], head=head, base=base, result=result)
    return results


def on_branch(revision, ref):
    return subprocess.run(["git", "merge-base", "--is-ancestor", revision, ref],
                          capture_output=True, timeout=30).returncode == 0


def observe_pr(public, policy, number):
    ws = public["workspace"]
    repo = ws["repository"]
    path = f"pulls/{number}"
    pr = github(repo, path)
    head, base = pr["head"], pr["base"]
    if any(end["repo"]["full_name"] != repo for end in (head, base)):
        raise ValueError("unexpected PR repository")
    issue_url = f"https://github.com/{repo}/issues/"
    body = "\n".join((pr["body"] or "").splitlines())
    for ref in (ws["issue"], ws["umbrella"]):
        if not re.search(re.escape(issue_url + str(ref["number"])) + r"(?![0-9])", body):
            raise ValueError("missing work issue or parent URL on PR")
    markers = re.findall(r"^(?:- )?`?factory-issue-key`?:[ \t]*`?([^\s`]+)`?[ \t]*$", body, re.M)
    if markers != [ws["issue"]["key"]]:
        raise ValueError("expected one matching work issue key on PR")
    ws["pullRequest"] = dict(number=number, headBranch=head["ref"], headRevision=head["sha"])
    pages = github(repo, f"actions/runs?event=pull_request&head_sha={head['sha']}&per_page=100", pages=True)
    runs = [run for page in pages for run in page["workflow_runs"]]
    if len(runs) != pages[0]["total_count"] or len({r["id"] for r in runs}) != len(runs):
        raise ValueError("incomplete workflow enumeration")
    status = "merged" if pr["merged"] else "draft" if pr["draft"] and pr["state"] == "open" else pr["state"]
    public.update(target=base["ref"], baseRevision=base["sha"], status=status,
                  workflows=workflows(policy, pr, runs))
    if pr["merged"]:
        commit = pr["merge_commit_sha"]
        public.update(mergeRevision=commit, onMain=on_branch(commit, "refs/remotes/origin/main"))
    latest = github(repo, path)
    if any(pr[k] != latest[k] for k in ("updated_at", "state", "draft", "merged", "body")) or any(
        pr[k]["sha"] != latest[k]["sha"] for k in ("base", "head")
    ):
        raise ValueError("PR changed during verification, repeat the read")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key", required=True, help="expected stable work issue key")
    parser.add_argument("--baseline", required=True, help="full SHA recorded at worktree creation")
    parser.add_argument("--pr", type=int, help="observe the linked PR and CI at this head")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--maker", action="store_true", help="Montréal maker leaf only")
    scope.add_argument("--monday", help="weekly publication date in America/Toronto")
    parser.add_argument("--bind-session", action="store_true", help="validate a private join in memory")
    args = parser.parse_args()
    policy = json.loads(read("cue", "export", PACKAGE, "-e", "policy"))
    repo = policy["repository"]
    origin = read("git", "remote", "get-url", "origin").removesuffix(".git")
    if origin not in (f"https://github.com/{repo}", f"git@github.com:{repo}"):
        raise ValueError("expected Factory origin")
    branch = read("git", "symbolic-ref", "--short", "HEAD")
    number = int(branch.split("/", 1)[1].split("-", 1)[0])
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", args.baseline) or not all(
        on_branch(args.baseline, ref) for ref in ("refs/remotes/origin/main", "HEAD")
    ):
        raise ValueError("baseline must belong to both main and this task history")
    child, parents = lineage(policy, number, args.key)
    sparse = read("git", "config", "--bool", "--default", "false", "--get", "core.sparseCheckout")
    public = dict(
        scope="montreal-maker-resources" if args.maker else "engineering",
        checkout="sparse" if sparse == "true" else "full", parents=parents,
        workspace=dict(repository=repo, governanceRevision=args.baseline,
                       issue=child, umbrella=parents[0],
                       worktree=dict(branch=branch, baselineRevision=args.baseline)),
    )
    if args.monday:
        public.update(scope="weekly-publication", monday=args.monday)
    if args.pr is not None:
        observe_pr(public, policy, args.pr)
    public = project(public)
    if args.bind_session:
        thread = os.environ.get("FACTORY_CONVERSATION_REF") or os.environ.get("CODEX_THREAD_ID")
        if not thread:
            raise ValueError("missing conversation reference")
        public = project(public, dict(
            issueKey=args.key, branch=branch, conversationRef=thread, hostRef=socket.gethostname(),
            worktreePath=read("git", "rev-parse", "--show-toplevel"), executionRevision=read("git", "rev-parse", "HEAD"),
        ))
    print(json.dumps(public, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (IndexError, KeyError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Monitoring handoff unverified: {exc}") from None
