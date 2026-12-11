"""Run with the Python interpreter of a clean wheel installation, outside the checkout."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from factory_github_governance.adapter import CONTRACT_DIR, cue


class InstalledCommandTests(unittest.TestCase):
    def test_wheel_resources_and_command(self):
        self.assertTrue(CONTRACT_DIR.is_relative_to(sys.prefix))
        self.assertEqual({p.stem for p in CONTRACT_DIR.glob("*.cue")}, {"contract", *cue("modules")})
        command = str(Path(sys.executable).with_name("factory-github-governance"))
        with tempfile.TemporaryDirectory() as work:
            # Disable Git and gh discovery and provide the PR over the MCP host protocol.
            Path(work, "cue").symlink_to(shutil.which("cue"))
            env = dict(os.environ, PATH=work)
            common = dict(cwd=work, env=env, text=True, capture_output=True)
            help_text = subprocess.run([command, "--help"], check=True, **common).stdout
            for flag in ("--repo", "--pr", "--head", "--mcp-host"):
                self.assertIn(flag, help_text)
            head = "a" * 40
            args = [command, "--repo", "fatb4f/factory", "--pr", "3", "--head", head, "--mcp-host"]
            obj = dict(
                number=3,
                html_url="https://github.com/fatb4f/factory/pull/3",
                head={"sha": head},
                base={"sha": head, "ref": "main"},
                body="",
                state="open",
                draft=True,
            )
            result = subprocess.run(
                args, input=json.dumps({"structuredContent": obj}) + "\n", check=True, **common
            )
            self.assertEqual(
                json.loads(result.stderr),
                {
                    "tool": "pull_request_read",
                    "arguments": {"owner": "fatb4f", "repo": "factory", "method": "get", "pullNumber": 3},
                },
            )
            report = json.loads(result.stdout)
            self.assertEqual((report["head"], report["state"]), (head, "unverified"))
            self.assertEqual(
                [(r["surface"], r["result"]) for r in report["acquisition"]],
                [
                    ("git-ls-remote", "unavailable"),
                    ("gh-pr-view", "unavailable"),
                    ("github-mcp", "observed"),
                ],
            )
            for pr, sha in [("invalid", head), ("0", head), ("3", "bad-sha")]:
                args[4], args[6] = pr, sha
                self.assertEqual(subprocess.run(args, **common).returncode, 2)


if __name__ == "__main__":
    unittest.main()
