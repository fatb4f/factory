"""Append a sample or replay a checkpoint. Never apply the suggested corrections."""

import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys

from observe import confined, millis, observe, sha
from telemetry import metrics

ROOT = Path(__file__).resolve().parents[2]


def encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value: object) -> str:
    return sha(encode(value))


def run(*args: str, payload=None) -> bytes:
    p = subprocess.run(args, cwd=ROOT, input=payload, capture_output=True, timeout=45)
    if p.returncode:
        raise ValueError(f"{args[0]} {args[1]} failed: " + p.stderr.decode(errors="replace")[:450])
    return p.stdout


def vet(schema: str, data: dict) -> None:
    run("cue", "vet", "-c", "./admin", "-d", schema, "json:", "-", payload=encode(data))


def policy() -> dict:
    plan = json.loads(run("cue", "export", "./admin", "-e", "contract"))
    for project in plan["inventory"]["projects"]:
        check_owner_projection(project)
    return plan


def check_owner_projection(project: dict) -> None:
    """Review the expected hash against its CUE owner before observing live bytes."""
    path = confined(ROOT, project["root"])
    if not (path / "profile.cue").is_file() or any(f.is_symlink() for f in path.glob("*.cue")):
        raise ValueError("missing or unsafe profile")
    constraint = (b'import stack "github.com/fatb4f/factory/python-stack:pythonstack"\n'
                  b'profile: stack.#IndependentPyproject\n')
    rendered = run("cue", "export", "./" + project["root"], "-", "-e", "profile.output",
                   "--out", "toml", payload=constraint)
    if sha(rendered) != project["desired"]["pyproject"]:
        raise ValueError("owner projection and reviewed digest differ")


def fingerprint(plan: dict) -> str:
    files = ["admin/*.cue", "admin/scripts/*.py", "admin/fixtures/**/*.cue",
             "python-stack/project_to_toml.py", "cue.mod/module.cue", "contracts/state/capability-reconciliation.cue",
             "contracts/state/reconciliation-telemetry/profile.cue", "python-stack/packaging.cue"]
    sources = {f.relative_to(ROOT).as_posix(): sha(f.read_bytes()) for glob in files for f in ROOT.glob(glob)}
    return digest([plan, sources])


def assess(sample: dict) -> dict:
    return json.loads(run("cue", "export", "./admin", "json:", "-", "-e",
                          "(#Assessment & {input: payload})", payload=encode({"payload": sample})))


def witness(sample: dict, observation: dict) -> str:
    meta = {k: sample[k] for k in ("revision", "policyDigest", "tooling")}
    return digest([meta, {k: v for k, v in observation.items() if k != "witness"}])


def revision() -> str:
    return run("git", "rev-parse", "HEAD").decode().strip()


def measure(plan: dict, tree: Path = ROOT) -> dict:
    tooling = {"python": platform.python_version(),
               "cue": run("cue", "version").decode().splitlines()[0].split()[2].removeprefix("v"),
               "uv": run("uv", "--version").decode().split()[1]}
    sample = {"revision": revision(), "policyDigest": fingerprint(plan), "tooling": tooling}
    observations = []
    for p in plan["inventory"]["projects"]:
        o = observe(tree, p)
        o["witness"] = witness(sample, o)
        observations.append(o)
    return dict(sample, observations=observations, evaluatedAt=millis())


def check_entry(entry: dict, expected: str, base: str) -> None:
    sample = entry["sample"]
    if sample["policyDigest"] != expected or sample["revision"] != base:
        raise ValueError("wrong policy or repository revision")
    for o in sample["observations"]:
        if o["witness"] != witness(sample, o):
            raise ValueError("witness mismatch")
    if digest({k: v for k, v in entry.items() if k != "digest"}) != entry["digest"]:
        raise ValueError("entry digest mismatch")


def verify(plan: dict, history: dict, expected: str) -> None:
    vet("#History", history)
    signature, base = fingerprint(plan), revision()
    for entry in history["entries"]:
        check_entry(entry, signature, base)
    if history["entries"][-1]["digest"] != expected:
        raise ValueError("checkpoint mismatch")


def append(plan: dict, sample: dict, prior: dict | None = None, expected: str | None = None) -> dict:
    if prior is not None:
        if not expected:
            raise ValueError("checkpoint required for extension")
        verify(plan, prior, expected)
    elif expected:
        raise ValueError("unexpected checkpoint")
    old = prior["entries"] if prior else []
    entry = {"sequence": len(old)+1, "parent": expected, "sample": sample}
    entry["digest"] = digest(entry)
    history = {"entries": [*old, entry]}
    if prior is not None:
        vet("#Transition", {"before": prior, "after": history})
    else:
        vet("#History", history)
    check_entry(entry, fingerprint(plan), revision())
    return history


def report(plan: dict, history: dict, now: int) -> dict:
    entry = history["entries"][-1]
    sample = entry["sample"]
    lifetime = plan["maintenance"]["maxAgeSeconds"] * 1000
    if sample["evaluatedAt"] > now or any(now-o["observedAt"] >= lifetime for o in sample["observations"]):
        raise ValueError("future or expired evidence")
    evaluated = assess(sample)
    pairs = [(r["capability"], r["disposition"]) for r in evaluated["rows"]]
    points = metrics(pairs)
    vet("#AdminMetricProjection", {"snapshot": points, "labels": [
        {"factory.admin.capability": c, "factory.admin.disposition": d} for c, d in pairs]})
    return {"status": evaluated["status"], "counts": evaluated["counts"],
            "metrics": points, "actions": sorted(set(evaluated["actions"])),
            "checkpoint": entry["digest"]}


def unique(items: list) -> dict:
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON key")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["check", "record", "replay"])
    parser.add_argument("--prior", type=Path, help="private history from an earlier record")
    parser.add_argument("--expect", help="previous head digest held outside that history")
    args = parser.parse_args()
    if bool(args.prior) != bool(args.expect) or (args.mode == "replay" and not args.prior):
        parser.error("use both --prior and --expect for replay or extension")
    plan = policy()
    prior = json.loads(args.prior.read_bytes(), object_pairs_hook=unique) if args.prior else None
    if args.mode == "replay":
        verify(plan, prior, args.expect)
        history = prior
    else:
        history = append(plan, measure(plan), prior, args.expect)
    output = report(plan, history, millis())
    if args.mode == "record":
        print(json.dumps(history, indent=2))
        print(output["checkpoint"], file=sys.stderr)
    else:
        output.pop("checkpoint")
        print(json.dumps(output, sort_keys=True))
    return plan["ci"]["statuses"][output["status"]]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        print(f"admin check incomplete: {error}", file=sys.stderr)
        sys.exit(2)
