"""Inventory the installed common environment and compare it with reviewed baseline locks."""

import argparse
import json
import re
import sys
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from importlib import metadata
from pathlib import Path
from urllib.request import urlopen

from common import digest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version


def latest(name, cutoff):
    url = f"https://pypi.org/pypi/{name}/json"
    with urlopen(url, timeout=30) as response:
        releases = json.load(response)["releases"]
    versions = []
    for label, files in releases.items():
        try:
            version = Version(label)
        except InvalidVersion:
            continue
        if version.is_prerelease or version.is_devrelease:
            continue
        if any(
            not f["yanked"]
            and datetime.fromisoformat(f["upload_time_iso_8601"]) <= cutoff
            for f in files
        ):
            versions.append(version)
    return str(max(versions))


def locked(path):
    return {
        canonicalize_name(name): version
        for name, version in re.findall(
            r"^([\w.-]+)==([^\s;]+)", path.read_text(), re.MULTILINE
        )
    }


def graph(cell, baseline, discovery, observatory_lock):
    cutoff = datetime.fromisoformat(json.loads(discovery.read_bytes())["observedAt"])
    selected = locked(cell / "common.lock")
    previous = {
        name: locked(baseline / (name + ".lock")) for name in ("ivac", "spaces")
    }
    previous["observatory"] = locked(observatory_lock)
    consumers = defaultdict(set)
    edges = defaultdict(set)
    roots = json.loads((cell / "roots.json").read_bytes())
    if Path(sys.prefix).resolve() != (cell / "env").resolve():
        raise ValueError("Run with the cell's installed interpreter")
    for owner, seeds in roots.items():
        queue = deque(map(Requirement, seeds))
        seen = set()
        while queue:
            req = queue.popleft()
            name = canonicalize_name(req.name)
            dist = metadata.distribution(name)
            if dist.version != selected[name] or not req.specifier.contains(
                dist.version
            ):
                raise ValueError(f"{name} differs from the expected resolution")
            consumers[name].add(owner)
            key = (name, frozenset(req.extras))
            if key in seen:
                continue
            seen.add(key)
            for child in map(Requirement, dist.requires or []):
                if not child.marker or any(
                    child.marker.evaluate({"extra": extra})
                    for extra in {"", *req.extras}
                ):
                    edges[name].add(str(child))
                    queue.append(child)
    if set(consumers) != set(selected):
        raise ValueError("Dependency graph does not cover every locked distribution")
    with ThreadPoolExecutor(max_workers=6) as pool:
        observed = dict(
            zip(
                selected,
                pool.map(lambda name: latest(name, cutoff), selected),
                strict=True,
            )
        )
    names = sorted(set(selected).union(*previous.values()))
    records = {
        name: {
            "baseline": {k: v[name] for k, v in previous.items() if name in v},
            "selected": selected.get(name),
            "latestStable": observed.get(name),
            "source": f"https://pypi.org/pypi/{name}/json",
            "candidateConsumers": sorted(consumers[name]),
            "requires": sorted(edges[name]),
        }
        for name in names
    }
    return {
        "revision": json.loads((cell / "measurement.json").read_bytes())["revision"],
        "asOf": cutoff.isoformat(),
        "interpreter": sys.version.split()[0],
        "roots": roots,
        "commonLock": digest((cell / "common.lock").read_bytes()),
        "packages": records,
        "metrics": {
            "locked": len(selected),
            "atLatestStable": sum(v == observed[k] for k, v in selected.items()),
            "baselinePackagesWithMultipleVersions": sum(
                len(set(r["baseline"].values())) > 1 for r in records.values()
            ),
            "candidatePackagesWithMultipleVersions": 0,
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("cell", "baseline", "discovery", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--observatory-lock", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(
            graph(args.cell, args.baseline, args.discovery, args.observatory_lock),
            indent=2,
        )
        + "\n"
    )
