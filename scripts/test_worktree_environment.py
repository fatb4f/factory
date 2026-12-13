"""Exercise the actual helper in a disposable repo with invented validation payloads."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ivac.generated.environment import Model


def command(cwd, *args, **kwargs):
    result = subprocess.run(
        args, check=False, cwd=cwd, capture_output=True, text=True, **kwargs
    )
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)
    return result.stdout.strip()


class WorktreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        base = Path(tmp.name)
        seed = base / "seed"
        seed.mkdir()
        paths = command(
            ROOT,
            "git",
            "ls-files",
            "AGENTS.md",
            "ivac",
            "contracts",
            "cue.mod",
            ".github/ISSUES",
            "personal/ivac",
            "runtime",
            "state",
            "scripts",
            "docs/development",
        )
        subprocess.run(
            ["git", "checkout-index", "--prefix", f"{seed}/", "--stdin"],
            cwd=ROOT,
            input=paths + "\n",
            text=True,
            check=True,
        )
        git = lambda *args: command(seed, "git", *args)
        git("init", "-b", "main")
        git("remote", "add", "origin", str(base / "unreachable"))
        (seed / "unrelated").mkdir()
        (seed / "unrelated/file").write_text("unrelated")
        (seed / "scripts/validation/integration.sh").write_text(
            """set -eu
python3 -c 'import os,sys,pydantic,subprocess
assert sys.prefix == os.environ["VIRTUAL_ENV"] == os.getcwd()+"/.venv"
assert subprocess.check_output(["python","-c","import sys;print(sys.prefix)"],text=True).strip() == sys.prefix
assert pydantic.__version__.startswith("2.")
assert "PYTEST_ADDOPTS" not in os.environ
assert "GIT_WORK_TREE" not in os.environ'
touch executed
"""
        )
        (seed / "scripts/validation/ivac-contracts.sh").write_text(
            "set -eu\ncue export ./ivac -e worktreeProfile >/dev/null\n"
        )
        git("add", ".")
        git("rm", "--cached", "scripts/worktree_environment.py")
        git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-m",
            "checkout-only baseline",
        )
        cls.older = git("rev-parse", "HEAD")
        git("add", "scripts/worktree_environment.py")
        git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-m",
            "fixture",
        )
        sha = git("rev-parse", "HEAD")
        git("update-ref", "refs/remotes/origin/main", sha)
        cls.seed = seed
        cls.sentinel = seed / ".venv"
        cls.sentinel.mkdir()
        (cls.sentinel / "unchanged").write_text("sentinel")
        cls.root = base / "trees/fix-1-fixture"
        output = command(
            seed,
            "bash",
            "scripts/create-task-worktree.sh",
            "--project",
            "ivac",
            "--baseline",
            sha,
            "--sparse",
            "--provision",
            "--offline",
            "fix",
            "1",
            "fixture",
            env=dict(os.environ, FACTORY_WORKTREE_ROOT=str(base / "trees")),
        )
        cls.first = json.loads(output.splitlines()[-1])
        cls.state = (
            Path(command(cls.root, "git", "rev-parse", "--absolute-git-dir"))
            / "ivac-environment.json"
        )
        cls.venv = cls.root / ".venv"
        cls.manifest = cls.root / "scripts/requirements-ivac-regulatory.txt"
        cls.marker = cls.root / "executed"

    def setUp(self):
        self.marker.unlink(missing_ok=True)

    def call_adapter(self, action="qualify", failure=None, suite="integration", **settings):
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "scripts/worktree_environment.py",
                action,
                "--project",
                "ivac",
                "--offline",
                "--suite",
                suite,
            ],
            check=False,
            env=dict(os.environ, **settings),
            cwd=self.root,
            text=True,
            capture_output=True,
        )
        self.assertEqual(
            result.returncode, int(bool(failure)), result.stderr + result.stdout
        )
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt, json.loads(self.state.read_text()))
        if failure:
            self.assertIn(failure, receipt["failure"])
            self.assertEqual(receipt["execution"], "blocked")
            self.assertFalse(self.marker.exists())
        return receipt

    def test_sparse_contracts_suite(self):
        self.assertFalse((self.root / "operations/project_layout.py").exists())
        self.call_adapter()
        receipt = self.call_adapter("validate", suite="contracts")
        self.assertEqual(receipt["suites"], {"contracts": 0})

    def test_fresh_sparse_offline_and_generated_transport(self):
        self.assertFalse((self.root / "unrelated").exists())
        self.assertEqual(self.first["qualification"], "passed")
        self.assertTrue(self.first["offline"])
        plan = json.loads(
            command(self.root, "cue", "export", "./ivac", "-e", "environmentPlan")
        )
        Model.model_validate({"plan": plan, "receipt": self.first})
        for changes in (
            {"provisioning": "failed"},
            {"interpreter": "usr/bin/python"},
            {"packages": {"pydantic": "1.10.0"}},
            {"action": "validate", "execution": "passed", "suites": {"fake": 0}},
            {
                "action": "validate",
                "execution": "failed",
                "failure": "test",
                "suites": {"contracts": 0},
            },
            {"suites": {"contracts": 0}},
        ):
            with self.subTest(changes=changes):
                result = subprocess.run(
                    [
                        "cue",
                        "vet",
                        "-c",
                        "./ivac",
                        "json:",
                        "-",
                        "-d",
                        "#EnvironmentReceipt",
                    ],
                    check=False,
                    cwd=self.root,
                    text=True,
                    input=json.dumps(self.first | changes),
                    capture_output=True,
                )
                self.assertNotEqual(result.returncode, 0)

    def test_older_checkout_without_provisioning(self):
        command(
            self.seed,
            "bash",
            "scripts/create-task-worktree.sh",
            "--project",
            "ivac",
            "--baseline",
            self.older,
            "--sparse",
            "fix",
            "2",
            "older",
            env=dict(os.environ, FACTORY_WORKTREE_ROOT=str(self.root.parent)),
        )
        older = self.root.parent / "fix-2-older"
        self.assertFalse((older / "scripts/worktree_environment.py").exists())
        self.assertFalse((older / ".venv").exists())

    def test_tool_shadow(self):
        shadow = self.venv / "bin/uv"
        shadow.write_text("#!/bin/sh\ntouch executed\n")
        shadow.chmod(0o755)
        try:
            self.call_adapter("provision", "shadows external tool")
        finally:
            shadow.unlink()

    def test_wrong_poppler(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "pdftotext"
            fake.write_text("#!/bin/sh\necho pdftotext version 26.11.0\n")
            fake.chmod(0o755)
            self.call_adapter(
                "qualify", "incompatible pdftotext", PATH=tmp + ":" + os.environ["PATH"]
            )

    def test_reuse_repeated_and_isolated(self):
        before = (self.venv / "pyvenv.cfg").stat()
        for _ in range(2):
            self.assertEqual(self.call_adapter("provision"), self.first)
        self.assertEqual(
            (self.venv / "pyvenv.cfg").stat().st_mtime_ns, before.st_mtime_ns
        )
        self.assertEqual(list(self.sentinel.iterdir()), [self.sentinel / "unchanged"])
        self.assertEqual((self.sentinel / "unchanged").read_text(), "sentinel")

    def test_subprocess_environment_and_overrides(self):
        self.call_adapter()
        self.call_adapter(
            "validate",
            VIRTUAL_ENV=str(self.sentinel),
            UV_SYSTEM_PYTHON="1",
            PYTHONPATH=str(self.sentinel),
            UV_CONSTRAINT="missing",
            UV_PROJECT_ENVIRONMENT="bad",
            GIT_WORK_TREE=str(self.sentinel),
            GIT_DIR=str(self.seed / ".git"),
            PYTEST_ADDOPTS="--collect-only",
            **{"BASH_FUNC_python3%%": "() { exit 19; }"},
        )
        self.assertTrue(self.marker.exists())

    def test_stale_and_corrupt_receipts(self):
        for content in ("{", json.dumps(dict(self.first, revision="0" * 40))):
            self.state.write_text(content)
            self.call_adapter("validate", "stale qualification")

    def test_missing_pydantic_restored(self):
        command(
            self.root,
            "uv",
            "--offline",
            "pip",
            "uninstall",
            "--python",
            str(self.venv / "bin/python"),
            "pydantic",
        )
        self.call_adapter("qualify", "required import")
        self.assertEqual(
            self.call_adapter("provision")["packages"]["pydantic"],
            self.first["packages"]["pydantic"],
        )

    def test_v1_api_rejected(self):
        package = next(self.venv.glob("lib/python*/site-packages/pydantic"))
        backup = package.rename(package.with_name("saved_pydantic"))
        try:
            package.mkdir()
            (package / "__init__.py").write_text('__version__ = "1.10.0"\n')
            self.call_adapter("qualify", "required import")
        finally:
            shutil.rmtree(package)
            backup.rename(package)

    def test_wrong_interpreter(self):
        exe = self.venv / "bin/python3"
        saved = exe.rename(exe.with_name("saved"))
        try:
            exe.write_text(
                '#!/bin/sh\necho \'["/wrong","/base","3.11.0","/wrong/python3"]\'\n'
            )
            exe.chmod(0o755)
            self.call_adapter("provision", "wrong or unisolated")
        finally:
            saved.replace(exe)

    def test_manifest_absent_or_changed(self):
        original = self.manifest.read_bytes()
        try:
            self.manifest.unlink()
            self.call_adapter("provision", "missing or unsafe input")
            self.manifest.write_bytes(original + b"# changed\n")
            self.call_adapter("provision", "unstaged dependency")
            command(self.root, "git", "add", str(self.manifest))
            self.call_adapter("provision", "stale closure")
        finally:
            self.manifest.write_bytes(original)
            command(self.root, "git", "add", str(self.manifest))
        self.call_adapter("qualify")

    def test_empty_cache_and_sync_failure(self):
        saved = self.venv.rename(self.root / "healthy")
        try:
            with tempfile.TemporaryDirectory() as empty:
                self.call_adapter(
                    "provision", "synchronization failed", UV_CACHE_DIR=empty
                )
                self.call_adapter("validate", "stale qualification")
        finally:
            if self.venv.exists():
                shutil.rmtree(self.venv)
            saved.rename(self.venv)

    def test_missing_cue_and_converter(self):
        with tempfile.TemporaryDirectory() as tmp:
            for tool in ("git", "cue", "uv"):
                Path(tmp, tool).symlink_to(shutil.which(tool))
                if tool == "git":
                    self.call_adapter("provision", "CUE unavailable", PATH=tmp)
            self.call_adapter("provision", "missing executable: pdftotext", PATH=tmp)

    def test_environment_symlink_escape(self):
        saved = self.venv.rename(self.root / "healthy")
        try:
            self.venv.symlink_to(self.sentinel, target_is_directory=True)
            self.call_adapter("provision", "unsafe virtual environment")
        finally:
            self.venv.unlink()
            saved.rename(self.venv)


if __name__ == "__main__":
    unittest.main(verbosity=2)
