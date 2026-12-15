"""Compare specific fetched publication revisions without advancing a ledger."""

import argparse
from datetime import datetime
import json
import re
import subprocess
from zoneinfo import ZoneInfo

from monitoring.results.project import decode, retained_file, retained_git

LEDGERS = ".agents/dispatcher/executions/"
WATCH = re.compile(r"world/([^/]+)/runs/[^/]+/manifest.json")


def day(ledger, task):
    stamp = datetime.fromisoformat(ledger["last_run_at"])
    if ledger["task_id"] != task or stamp.tzinfo is None:
        raise ValueError("mismatched task or missing UTC offset")
    return stamp.astimezone(ZoneInfo("America/Toronto")).date().isoformat()


def candidate(main, head, current):
    common, = retained_git("merge-base", "--all", main, head).decode().split()
    changes = retained_git("diff", "--no-renames", "--name-only", "-z", common, head,
                           "--", LEDGERS, "world").decode().split("\0")
    ledgers, sources = {}, []
    for path in changes:
        if path.startswith(LEDGERS) and path.endswith(".json"):
            task = path[len(LEDGERS):-5]
            ledgers[task] = day(decode(retained_file(head, path)), task)
            if retained_git("ls-tree", main, "--", path):
                current[task] = day(decode(retained_file(main, path)), task)
        match = WATCH.fullmatch(path)
        if match:
            for event in decode(retained_file(head, path)).get("events", []):
                p = event["provenance"]
                if p["recordID"].startswith("https://"):
                    item = dict(target=match[1], record=p["recordID"], revision=p["revision"])
                    if item not in sources:
                        sources.append(item)
    return dict(head=head, ledgers=ledgers, sources=sources)


def compare(main, heads):
    current = {}
    items = [candidate(main, head, current) for head in heads]
    return decode(subprocess.check_output(
        ["cue", "export", "./monitoring/governance", "json:", "-", "-d", "#PublicationReview"],
        input=json.dumps(dict(main=main, current=current, candidates=items)).encode(),
    ))


def check_ledger_progress(base, head):
    """A weekly PR may record a same-day retry but must never rewind a ledger."""
    tasks = decode(subprocess.check_output(["cue", "export", "registry.cue", "-e", "tasks"]))
    weekly = [LEDGERS + task + ".json" for task, spec in tasks.items()
              if spec["cadence"]["frequency"] == "weekly"]
    common, = retained_git("merge-base", "--all", base, head).decode().split()
    changed = retained_git("diff", "--no-renames", "--name-only", "-z", common, head, "--", *weekly)
    for path in filter(None, changed.decode().split("\0")):
        task = path[len(LEDGERS):-5]
        proposed = decode(retained_file(head, path))
        day(proposed, task)
        subprocess.run(
            ["cue", "vet", "-c", "./monitoring/governance", "json:", "-", "-d", "#CompletedLedger"],
            input=json.dumps(proposed).encode(), check=True,
        )
        if retained_git("ls-tree", base, "--", path):
            old = decode(retained_file(base, path))
            day(old, task)
            if datetime.fromisoformat(proposed["last_run_at"]) < datetime.fromisoformat(old["last_run_at"]):
                raise ValueError(f"publication would rewind {task}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("heads", nargs="+", help="fetched PR head refs or full commit IDs")
    refs = parser.parse_args().heads

    def resolve(ref):
        return retained_git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()

    print(json.dumps(compare(resolve("refs/remotes/origin/main"), [resolve(r) for r in refs]), indent=2))
