"""Observe stable native and CI upstreams independently of installation."""

import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from urllib.request import urlopen

GITHUB = {
    "actions/checkout": "all validation workflows",
    "actions/setup-python": "contract validation and Observatory",
    "actions/setup-java": "Observatory",
    "actions/upload-artifact": "Cyber Incident Watch",
    "cue-lang/setup-cue": "CUE workflows",
    "open-telemetry/opentelemetry-collector": "observability",
    "open-telemetry/weaver": "observability",
    "systemd/systemd": "proposed Compute host",
    "jqlang/jq": "contract validation",
    "structurizr/structurizr": "Observatory",
    "adoptium/temurin21-binaries": "Observatory Java 21",
}
TARBALLS = {
    "s6": ("https://skarnet.org/software/s6/", "proposed Compute"),
    "s6-rc": ("https://skarnet.org/software/s6-rc/", "proposed Compute"),
    "poppler": ("https://poppler.freedesktop.org/", "IVAC extraction"),
    "bash": ("https://ftp.gnu.org/gnu/bash/", "validation scripts"),
    "coreutils": ("https://ftp.gnu.org/gnu/coreutils/", "validation scripts"),
    "git": ("https://www.kernel.org/pub/software/scm/git/", "all validation workflows"),
}


def gh(endpoint):
    return json.loads(
        subprocess.check_output(["gh", "api", endpoint], stderr=subprocess.DEVNULL)
    )


BASELINE_ACTIONS = {
    "actions/checkout": "v4",
    "actions/setup-python": "v5",
    "actions/setup-java": "v4",
    "actions/upload-artifact": "v4",
    "cue-lang/setup-cue": "v1.0.0",
}


def action_dependencies(repo, revision):
    url = f"https://raw.githubusercontent.com/{repo}/{revision}/package-lock.json"
    with urlopen(url, timeout=30) as response:
        raw = response.read()
    return {
        "url": url,
        "digest": "sha256:" + hashlib.sha256(raw).hexdigest(),
        "packageLocations": len(json.loads(raw)["packages"]) - 1,
    }


def hosted_image():
    releases = gh("repos/actions/runner-images/releases?per_page=100")
    release = max(
        (
            r
            for r in releases
            if r["tag_name"].startswith("ubuntu24/")
            and not r["prerelease"]
            and not r["draft"]
        ),
        key=lambda r: r["published_at"],
    )
    asset = next(
        a for a in release["assets"] if a["name"] == "sbom.ubuntu-24.04.json.zip"
    )
    return {
        "source": release["html_url"],
        "version": release["tag_name"],
        "published": release["published_at"],
        "status": "observed",
        "consumer": "ubuntu-24.04 validation",
        "sbom": {"url": asset["browser_download_url"], "digest": asset["digest"]},
    }


def observe(name):
    if name in GITHUB:
        url = f"https://api.github.com/repos/{name}/releases/latest"
        result = {"source": url, "consumer": GITHUB[name]}
    else:
        url, owner = TARBALLS[name]
        result = {"source": url, "consumer": owner}
    try:
        if name in GITHUB:
            release = gh(f"repos/{name}/releases/latest")
            tag = release["tag_name"]
            result.update(
                version=tag,
                revision=gh(f"repos/{name}/commits/{tag}")["sha"],
                published=release["published_at"],
            )
            if name in BASELINE_ACTIONS:
                base = gh(f"repos/{name}/commits/{BASELINE_ACTIONS[name]}")["sha"]
                result["dependencyLocks"] = {
                    "baseline": action_dependencies(name, base),
                    "candidate": action_dependencies(name, result["revision"]),
                }
        else:
            with urlopen(url, timeout=30) as response:
                page = response.read().decode()
            versions = re.findall(
                rf'href="[^"]*?{re.escape(name)}-([0-9]+(?:\.[0-9]+)+)\.tar\.(?:gz|xz)"',
                page,
                re.IGNORECASE,
            )
            result["version"] = max(
                versions, key=lambda v: tuple(map(int, v.split(".")))
            )
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError) as error:
        result.update(status="unresolved", reason=type(error).__name__)
    else:
        result["status"] = "observed"
    return name, result


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=6) as pool:
        records = dict(pool.map(observe, sorted(set(GITHUB) | set(TARBALLS))))
    records["actions/runner-images"] = hosted_image()
    print(
        json.dumps(
            {
                "observedAt": datetime.now(UTC).isoformat(),
                "upstreams": records,
            },
            indent=2,
        )
    )
