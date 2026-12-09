"""Check every deployed resolution and exercise workspace failure paths offline."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "python-stack/project_to_toml.py"


def manifest(directory):
    return tomllib.loads((directory / "pyproject.toml").read_text())


def check_toolchain():
    pins = json.loads(subprocess.check_output(
        ["cue", "export", "./python-stack:pythonstack", "-e", "toolchain"], cwd=ROOT))
    assert pins == json.loads((ROOT / "python-stack/tests/packaging-toolchain.json").read_text())
    assert ".".join(map(str, sys.version_info[:3])) == pins["python"]
    assert subprocess.check_output(["cue", "version"], text=True).split()[:3] == [
        "cue", "version", "v" + pins["cue"]]
    assert subprocess.check_output(["uv", "--version"], text=True).split()[1] == pins["uv"]
    # Setup runs before CUE is available. Check both literal and fixture-fed steps.
    actions = {"cue-lang/setup-cue": "cue", "actions/setup-python": "python",
               "astral-sh/setup-uv": "uv"}
    for workflow in (ROOT / ".github/workflows").glob("*.yml"):
        lines = workflow.read_text().splitlines()
        for i, line in enumerate(lines):
            action = line.partition("uses: ")[2].partition("@")[0]
            if action in actions:
                tool = actions[action]
                key = "python-version" if tool == "python" else "version"
                expected = ("v" if tool == "cue" else "") + pins[tool]
                version = None
                for field in lines[i + 1:]:
                    if field.lstrip().startswith("- "):
                        break
                    if field.strip().startswith(key + ":"):
                        version = field.split(":", 1)[1].strip().strip("\"'")
                        break
                assert version in (expected, "${{ steps.pins.outputs." + tool + " }}"), (
                    workflow, tool, version, expected)
    return "==" + pins["python"]


def check_locks():
    required = check_toolchain()
    topology = manifest(ROOT)["tool"]["uv"]["workspace"]
    # A new manifest must have an explicit resolution owner before CI can use it.
    tracked = set(subprocess.check_output(
        ["git", "ls-files", "--", "pyproject.toml", "*/pyproject.toml", "uv.lock", "*/uv.lock",
         "uv.toml", "*/uv.toml"], text=True, cwd=ROOT).splitlines())
    expected = {"pyproject.toml", "uv.lock"}
    expected.update(f"{name}/pyproject.toml" for name in topology["members"])
    for name in topology["exclude"]:
        expected.update({f"{name}/pyproject.toml", f"{name}/uv.lock"})
    assert tracked == expected, f"unclassified or missing packaging inputs: {tracked ^ expected}"

    for name in [".", *topology["members"], *topology["exclude"]]:
        assert manifest(ROOT / name)["project"]["requires-python"] == required, name

    # The synthetic fixture has its own pinned interpreter and CI job.
    for name in [".", *topology["exclude"]]:
        if name == "python-stack/tests/packaging-fixture":
            continue
        path = ROOT / name
        lock = path / "uv.lock"
        assert lock.is_file() and not lock.is_symlink(), lock
        subprocess.run(["uv", "lock", "--check", "--offline", "--no-python-downloads",
                        "--python", sys.executable], cwd=path, check=True)

    # Compatibility inputs for older checkouts and external commands must agree
    # with the owning projections. Resolution and CI consume the locks instead.
    def pins(name):
        return manifest(ROOT / name)["project"]["dependencies"]

    def legacy(name):
        return [s for s in (ROOT / name).read_text().splitlines() if s and not s.startswith("#")]

    assert pins("ivac") == legacy("scripts/requirements-ivac-regulatory.txt")
    assert pins("spaces") == legacy("scripts/requirements-chatgpt-spaces.txt")
    assert pins("cyber-incidents") == legacy("projects/cyber-incidents/upstream-monitor/requirements-weekly.txt")
    include, *extra = legacy("monitoring/defensive/requirements.txt")
    assert include == "-r ../../projects/cyber-incidents/upstream-monitor/requirements-weekly.txt"
    assert pins("monitoring/defensive") == pins("cyber-incidents") + extra
    assert any(dep.startswith('ibis-framework[duckdb]==') for dep in pins('ivac'))


def check_workspace(base):
    # Use the real manifests and pins with only the packaging CUE inputs.
    for name in ("cue.mod/module.cue", "python-stack/packaging.cue", "python-stack/rollout.cue",
                 "ivac/profile.cue", "pyproject.toml", "ivac/pyproject.toml", "uv.lock"):
        (base / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, base / name)

    def project(mode, error=None):
        result = subprocess.run([sys.executable, ADAPTER, mode, ".", "--module", base],
                                cwd=base, capture_output=True, text=True)
        if error is None:
            assert result.returncode == 0, result.stderr
        else:
            assert result.returncode and error in result.stderr, result.stderr

    root = base / "pyproject.toml"
    original = root.read_bytes()
    project("check")
    root.write_bytes(original + b"# drift\n")
    project("check", "generated TOML drift")
    member = base / "ivac/profile.cue"
    source = member.read_text()
    member.write_text(source.replace('member: "ivac"', 'member: "spaces"'))
    project("generate", "conflicting values")
    assert root.read_bytes() == original + b"# drift\n"
    member.write_text(source)
    for name in ("ivac/uv.lock", "ivac/uv.toml", "uv.toml"):
        target = base / name
        target.touch()
        project("generate", "root lock" if name.endswith(".lock") else "override")
        target.unlink()
    project("generate")
    assert root.read_bytes() == original
    assert (base / "ivac/pyproject.toml").read_bytes() == (ROOT / "ivac/pyproject.toml").read_bytes()
    lock = (base / "uv.lock").read_bytes()
    # A dependency-free candidate makes the stale-lock check deterministic
    # even when the caller has never cached any PyPI metadata.
    for path in (root, base / "ivac/pyproject.toml"):
        path.write_text("".join("dependencies = []\n" if line.startswith("dependencies = ")
                                else line for line in path.read_text().splitlines(keepends=True)))
    env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(base / ".venv"))
    result = subprocess.run(["uv", "sync", "--locked", "--offline", "--all-packages",
                             "--python", sys.executable], cwd=base, env=env, capture_output=True, text=True)
    assert result.returncode and "needs to be updated" in result.stderr, result.stderr
    assert (base / "uv.lock").read_bytes() == lock
    (base / "ivac").rename(base / "absent")
    project("check", "No such file")


if __name__ == "__main__":
    check_locks()
    with TemporaryDirectory() as temp:
        check_workspace(Path(temp))
    print("Factory locks, legacy pins, workspace projection and fail-closed checks passed")
