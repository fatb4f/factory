"""Project a retained watch manifest with CUE. Run from the Factory root."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from .models import Run

ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / "monitoring/results"


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def decode(data):
    return json.loads(data, object_pairs_hook=unique_keys)


def encode(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()


def cue_export(definition, obj):
    return decode(subprocess.check_output(
        ["cue", "export", "./monitoring/results", "json:", "-", "-d", definition],
        cwd=ROOT, input=encode(obj),
    ))


def check_run(run):
    if cue_export("#RegisteredRun", run) != run:
        raise ValueError("incomplete normalized envelope")


def retained_git(*args):
    # Resolve provenance in this clone, using original objects and ancestry.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_GRAFT_FILE=os.devnull, GIT_NO_LAZY_FETCH="1")
    return subprocess.check_output(["git", "-c", "advice.graftFileDeprecated=false", *args], cwd=ROOT, env=env)


def project(target, run_id) -> Run:
    if not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", target) or not re.fullmatch("[0-9]{8}T[0-9]{6}Z", run_id):
        raise ValueError("invalid target or run identifier")
    shallow = retained_git("rev-parse", "--is-shallow-repository")
    if shallow.strip() != b"false":
        raise ValueError("source provenance requires complete Git history")
    from .cyber import STREAMS, project_daily
    if target in STREAMS:
        run = project_daily(target, run_id)
        run["results"].sort(key=lambda item: item["itemID"])
        run["gaps"].sort()
        return run
    path = f"world/{target}/runs/{run_id}/manifest.json"
    commit = retained_git("log", "-1", "--format=%H", "HEAD", "--", path).decode().strip()
    if not commit:
        raise ValueError(f"no retained manifest for {target}/{run_id}")
    # Read from the committed tree, independently of working-copy contents.
    raw = retained_git("cat-file", "blob", f"{commit}:{path}")
    manifest = decode(raw)
    if manifest.get("runID") != run_id:
        raise ValueError("manifest run ID differs from its storage path")
    artifact = {"uri": f"https://github.com/fatb4f/factory/blob/{commit}/{path}", "sha256": sha256(raw).hexdigest()}
    constrained = cue_export("#Watch", {"target": target, "manifest": manifest, "artifact": artifact})
    if constrained["manifest"] != manifest:
        raise ValueError("incomplete upstream manifest")
    run = constrained["run"]
    run["results"].sort(key=lambda item: item["itemID"])
    run["gaps"].sort()
    return run


def literal(text):
    # Indented Markdown code blocks render upstream text literally, including
    # embedded headings, HTML, code fences and apparent links.
    return "\n".join("    " + line for line in text.split("\n"))


def markdown(run: Run):
    time_label = ("Checked", run["checkedAt"]) if "checkedAt" in run else ("", run["generatedAt"])
    display_time = " ".join(part for part in time_label if part)
    lines = [f"# {run['targetID']} · {run['runID']}", "",
             f"Task `{run['taskID']}` · {display_time}",
             "", f"Publication **{run['publication']}** · Coverage **{run['coverage']}**",
             "", "Upstream outcome", "", literal(run["upstreamOutcome"]),
             "", f"Upstream artifact <{run['artifact']['uri']}>", "", f"SHA-256 `{run['artifact']['sha256']}`"]
    if run["gaps"]:
        lines.extend(["", "## Coverage gaps", "", literal("\n".join(run["gaps"]))])
    for item in run["results"]:
        source = item["source"]
        lines.extend(["", "## " + item["kind"], "", literal(item["title"]), "",
                      literal(item["summary"]), "", f"Assessment **{item['assessment']}**" + (f" · {item['observedAt']}" if "observedAt" in item else ""),
                      "", f"Source <{source['uri']}>", "", literal(encode(source).decode().rstrip())])
        if "cyber" in item:
            lines.extend(["", "Native Cyber observation", "", literal(encode(item["cyber"]).decode().rstrip())])
        for evidence in item["evidence"]:
            lines.extend(["", f"{evidence['role']} <{evidence['uri']}>", "", literal(evidence["locator"])])
        if "decisionRef" in item:
            lines.extend(["", f"Upstream decision <{item['decisionRef']}>"])
    return ("\n".join(lines) + "\n").encode()


def main():
    from .storage import publish

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target")
    parser.add_argument("run_id")
    parser.add_argument("--format", choices=["json", "markdown"], default="json")
    parser.add_argument("--publish", action="store_true", help="append to the target's normalized history")
    args = parser.parse_args()
    if args.publish:
        publish(STORE, args.target, args.run_id)
    else:
        run = project(args.target, args.run_id)
        sys.stdout.buffer.write(encode(run) if args.format == "json" else markdown(run))


if __name__ == "__main__":
    main()
