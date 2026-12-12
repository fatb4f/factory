"""Command line entry point for the installed governance reporter."""

import json
import re
import sys

from typing import Annotated

from cyclopts import App, Parameter, validators

from .adapter import GitHub, cue, evaluate
from .mcp import host_call

app = App(name="factory-github-governance")


def valid_head(_type: type, value: str) -> None:
    if not re.fullmatch("[a-f0-9]{40}", value):
        raise ValueError("Expected a full lowercase head SHA")


@app.default
def report(
    *,
    repo: str,
    pr: Annotated[int, Parameter(validator=validators.Number(gte=1))],
    head: Annotated[str, Parameter(validator=valid_head)],
    mcp_host: bool = False
) -> None:
    """Report GitHub governance evidence at a pull request head.

    Parameters
    ----------
    repo
        Repository in owner/name form.
    pr
        Pull request number.
    head
        Full head commit SHA.
    mcp_host
        Dispatch MCP reads over stderr/stdin JSON lines.
    """
    policy = cue("policy")
    api = GitHub(repo, policy["routing"], host_call if mcp_host else None)
    json.dump(evaluate(api, pr, head, policy, verify_git=True), sys.stdout, indent=2)
    print()


def main() -> None:
    app()
