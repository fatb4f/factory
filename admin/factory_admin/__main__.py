"""Run admin operations from any directory in a trusted Factory checkout."""

import argparse
import json
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import get_args

from scripts.contract_io import ROOT, unique

from . import conversations, github, policy, worktrees
from .generated import Command


def status(args: argparse.Namespace) -> dict:
    platform = policy.current()
    inventory = worktrees.inventory(args.root)
    return {
        "platform": platform["name"],
        "purpose": platform["purpose"],
        "repository": platform["github"]["repository"],
        "head": worktrees._git(args.root, "rev-parse", "HEAD"),
        "origin_main": inventory["origin_main"],
        "worktrees": len(inventory["worktrees"]),
        "stale": sum(row["stale"] for row in inventory["worktrees"]),
    }


def validate(args: argparse.Namespace) -> dict:
    checks = policy.validate()
    for name in ("admission", "delivery"):
        source = getattr(args, name)
        if source:
            policy.vet("#" + name.title(), json.loads(source.read_bytes(), object_pairs_hook=unique))
            checks[name] = "passed"
    return checks


def upkeep(args: argparse.Namespace) -> dict:
    """Report gaps independently without fetching, modifying or scheduling anything."""
    report = status(args)
    report["validation"] = policy.validate()
    actions = []
    if report["origin_main"] is None:
        actions.append("Refresh origin/main before planning a worktree.")
    if report["stale"]:
        actions.append("Inspect stale worktrees before reconciliation.")
    try:
        report["daily"] = conversations.handle(args)
        if report["daily"]["unclassified"]:
            actions.append("Review unclassified local exports.")
        if report["daily"]["records"] and not report["daily"]["verified"]:
            actions.append("Review the conversations plan before applying it.")
    except conversations.ExportError as exc:
        report["daily"] = {"status": "incomplete"}
        actions.append(str(exc))
    return {**report, "actions": actions}


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(prog="factory-admin", description=__doc__)
    cli.set_defaults(root=ROOT)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="summarize the checkout").set_defaults(handler=status)
    check = commands.add_parser("validate", help="verify contracts, projections and lock")
    check.add_argument("--admission", type=Path, help="check a proposed project's JSON dossier")
    check.add_argument("--delivery", type=Path, help="check terminal workflow evidence in JSON")
    check.set_defaults(handler=validate)
    for adapter in (worktrees, github, conversations):
        adapter.register(commands)
    plan = commands.add_parser("upkeep", help="plan local daily maintenance")
    plan.add_argument("--source", type=Path, default=Path.home() / "ChatGPT")
    plan.add_argument("--date", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    plan.set_defaults(handler=upkeep, apply=False)
    if set(commands.choices) != set(get_args(Command)):
        raise ValueError("command set differs from projected policy")
    return cli


def main() -> int:
    cli = parser()
    args = cli.parse_args()
    try:
        if getattr(args, "apply", False):
            policy.validate()
            if args.command not in policy.current()["effects"]["explicitApply"]:
                raise ValueError("operation has no apply authority")
        elif args.command == "github":
            policy.validate()
        elif args.command in ("worktrees", "conversations"):
            policy.current()
        report = args.handler(args)
    except (OSError, subprocess.SubprocessError):
        cli.exit(2, "Required tool or input unavailable. Check the checkout and installed tools.\n")
    except (RuntimeError, ValueError) as exc:
        cli.exit(2, f"{exc}\n")
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
