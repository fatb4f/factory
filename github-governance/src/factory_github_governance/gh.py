from __future__ import annotations
import json
import os
import subprocess
from .transport import Object, Unavailable


def cli(args: list[str], payload: Object | None = None) -> Object:
    # Never place credentials or issue/PR text on the command line.
    try:
        result = subprocess.run(
            ["gh", *args],
            input=json.dumps(payload) if payload else "",
            text=True,
            capture_output=True,
            timeout=25,
            env=dict(os.environ, GH_PROMPT_DISABLED="1", GH_HOST="github.com"),
        )
        if result.returncode:
            raise Unavailable(f"gh exited {result.returncode}")
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise Unavailable("gh unavailable or returned incomplete JSON") from exc


def pr_view(repo: str, number: int) -> Object:
    view = cli(
        [
            "pr",
            "view",
            str(number),
            "--repo",
            f"github.com/{repo}",
            "--json",
            "number,url,headRefOid,baseRefOid,baseRefName,body,state,isDraft",
        ]
    )
    return {
        "number": view["number"],
        "html_url": view["url"],
        "head": {"sha": view["headRefOid"]},
        "base": {"ref": view["baseRefName"], "sha": view["baseRefOid"]},
        "body": view["body"],
        "state": view["state"].lower(),
        "draft": view["isDraft"],
    }


def api(path: str, payload: Object | None) -> Object:
    args = ["api", "--hostname", "github.com", path]
    return cli(args + (["--input", "-"] if payload is not None else ["--method", "GET"]), payload)
