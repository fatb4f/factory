import os
import re
import subprocess
from .transport import Conflict, Unavailable


def verify(repo: str, number: int, head: str) -> None:
    ref = f"refs/pull/{number}/head"
    try:
        result = subprocess.run(
            ["git", "ls-remote", "--exit-code", f"https://github.com/{repo}.git", ref],
            capture_output=True,
            text=True,
            timeout=15,
            stdin=subprocess.DEVNULL,
            env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
        )
    except (OSError, subprocess.TimeoutExpired):
        raise Unavailable("Git pull ref unavailable")
    if result.returncode or not re.fullmatch(r"[0-9a-f]{40}\s+" + re.escape(ref), result.stdout.strip()):
        raise Unavailable("Git pull ref unavailable")
    if result.stdout.split()[0] != head:
        raise Conflict("Git pull ref disagrees with the supplied PR head")
