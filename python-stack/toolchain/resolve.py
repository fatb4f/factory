"""Resolve the GNU/Linux x86-64 validation matrix from upstream release metadata."""

import argparse
import json
import re
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from common import export, validate, write


def fetch(url):
    with urllib.request.urlopen(url, timeout=90) as response:
        return response.read()


def release(repo, selector):
    return json.loads(fetch(f"https://api.github.com/repos/{repo}/releases/{selector}"))


def artifact(tool, version, repo, metadata, name):
    if metadata["draft"] or metadata["prerelease"]:
        raise ValueError("release is withdrawn from the stable channel")
    (asset,) = [
        a for a in metadata["assets"] if a["name"] == name and a["state"] == "uploaded"
    ]
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", asset["digest"] or ""):
        raise ValueError(f"missing artifact digest for {name}")
    return {
        "tool": tool,
        "version": version,
        "distributor": repo,
        "platform": "linux-x86_64-gnu",
        "source": asset["browser_download_url"],
        "digest": asset["digest"],
    }


def resolve(output):
    sources = export("sources")
    baseline = export("baselinePolicy")
    page = fetch(sources["cpython"]["channels"]["stable"]["ref"]).decode()
    versions = set(re.findall(r"Download Python (3\.\d+\.\d+)<", page))
    (latest,) = versions
    cue_repo = "cue-lang/cue"
    python_repo = "astral-sh/python-build-standalone"
    cue_release = release(cue_repo, "latest")
    python_release = release(python_repo, "latest")
    observations = {}
    artifacts = {}
    for name, version, build, cue in [
        (
            "baseline",
            baseline["cpython"],
            release(python_repo, "tags/" + baseline["build"]),
            release(cue_repo, "tags/" + baseline["cue"]),
        ),
        ("candidate", latest, python_release, cue_release),
    ]:
        tag = cue["tag_name"]
        if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
            raise ValueError("unexpected stable CUE tag")
        artifacts[name] = {
            "cue": artifact("cue", tag, cue_repo, cue, f"cue_{tag}_linux_amd64.tar.gz"),
            "cpython": artifact(
                "cpython",
                version,
                python_repo,
                build,
                f"cpython-{version}+{build['tag_name']}-x86_64-unknown-linux-gnu-install_only.tar.gz",
            ),
        }
    for tool, a in artifacts["candidate"].items():
        observations[tool] = {
            "source": tool,
            "channel": "stable",
            "status": "resolved",
            "version": a["version"],
            "evidence": [sources[tool]["channels"]["stable"]["ref"], a["source"]],
        }
    write(
        output,
        {
            "observedAt": datetime.now(UTC).isoformat(),
            "observations": observations,
            "artifacts": artifacts,
        },
    )

    validate(output, "#Discovery")


def resolve_development(output):
    packages = {}
    for name, source in export("developmentSources").items():
        metadata = json.loads(fetch(source["metadata"]))
        releases = {
            tuple(map(int, version.split("."))): (version, assets)
            for version, assets in metadata["releases"].items()
            if re.fullmatch(r"[0-9]+(?:[.][0-9]+)*", version)
            and any(not asset["yanked"] for asset in assets)
        }
        version, assets = releases[max(releases)]
        (sdist,) = [
            a for a in assets if a["packagetype"] == "sdist" and not a["yanked"]
        ]
        packages[name] = {
            "observation": {
                "source": name,
                "channel": "stable",
                "status": "resolved",
                "version": version,
                "evidence": [source["metadata"], sdist["url"]],
            },
            "sdist": {
                "source": sdist["url"],
                "digest": "sha256:" + sdist["digests"]["sha256"],
            },
        }
    write(output, {"observedAt": datetime.now(UTC).isoformat(), "packages": packages})
    validate(output, "#DevelopmentDiscovery")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument(
        "--development",
        action="store_true",
        help="resolve the catalogued PyPI development source releases",
    )
    args = p.parse_args()
    if args.development:
        resolve_development(args.output)
    else:
        resolve(args.output)
