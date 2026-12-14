"""Read-only CI replay of new world watch bundles on a PR checkout."""

import argparse
import os
from pathlib import Path
import re
import subprocess

from monitoring.governance.pending import check_ledger_progress
from monitoring.results import project as results
from scripts.artifact_integrity import verified_artifacts
from scripts.industrial_constraints_authority import verify_contract_revision

TARGETS = (
    "canada-clean-energy",
    "canada-climate-readiness",
    "engineering-signals",
    "industrial-constraints",
    "industrial-signals",
)


def revisions(base, head):
    if base is None and head is None:
        if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
            return None
        pr = results.decode(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())["pull_request"]
        base, head = pr["base"]["sha"], pr["head"]["sha"]
    if not all(isinstance(s, str) and re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", s)
               for s in (base, head)):
        raise ValueError("supply both full base and head commit IDs")
    return base, head


def qualify(target, definition, value):
    output = subprocess.check_output(
        ["cue", "export", f"./contracts/world/{target}", "json:", "-", "-d", definition],
        cwd=results.ROOT, input=results.encode(value), env={**os.environ, "CUE_REGISTRY": "none"},
    )
    if results.decode(output) != value:
        raise ValueError(f"incomplete native {definition} for {target}")


def check_bundle(target, run_id, directory, head):
    def read(name):
        return results.retained_file(head, f"{directory}/{name}")

    manifest = results.decode(read("manifest.json"))
    if manifest["runID"] != run_id:
        raise ValueError(f"manifest run ID differs from {directory}")
    if target != "industrial-constraints":
        qualify(target, "#RunManifest", manifest)
        return

    # Qualify the native artifact names before reading any referenced bytes.
    qualify(target, "#EventWatchRunManifest", manifest)
    names = results.retained_git("ls-tree", "-z", "--name-only", f"{head}:{directory}")
    if set(names.decode().split("\0")[:-1]) != {"manifest.json", *manifest["artifacts"].values()}:
        raise ValueError("unexpected or missing native bundle artifact")
    files = verified_artifacts(manifest, read)
    evidence = results.decode(files["evidence"])
    qualify(target, "#EventWatchSeal", {"manifest": manifest, "evidence": evidence})
    verify_contract_revision(results.ROOT, manifest, head, evidence)


def check(base, head):
    git = results.retained_git
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("watch validation requires full history")
    # Use the candidate or Actions test merge for contracts and the PR head for artifacts.
    tip, *parents = git("rev-list", "-1", "--parents", "HEAD").decode().split()
    if tip != head and parents != [base, head]:
        raise ValueError("check out the candidate head or its base/head test merge")
    common, = git("merge-base", "--all", base, head).decode().split()
    paths = git("diff", "--no-renames", "--name-only", "-z", common, head, "--",
                *(f"world/{target}/runs" for target in TARGETS))
    runs = set()
    for path in paths.decode().split("\0"):
        if not path:
            continue
        _, target, _, run_id, *files = path.split("/")
        if not files and run_id == "README.md":
            continue
        results.validate_selection(target, run_id)
        runs.add((target, run_id))

    for target, run_id in sorted(runs):
        directory = f"world/{target}/runs/{run_id}"
        # A concurrent addition on main can collide even when the PR only adds files.
        if any(git("ls-tree", "-z", rev, "--", directory) for rev in {common, base}):
            raise ValueError(f"retained run already exists: {directory}")
        if git("ls-tree", "-z", tip, "--", directory) != git("ls-tree", "-z", head, "--", directory):
            raise ValueError(f"merged bundle differs from candidate: {directory}")
        check_bundle(target, run_id, directory, head)
    return len(runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base")
    parser.add_argument("--head")
    args = parser.parse_args()
    pair = revisions(args.base, args.head)
    if pair:
        print(f"Validated {check(*pair)} new world watch bundles.")
        check_ledger_progress(*pair)


if __name__ == "__main__":
    main()
