"""Qualify the independent fixture in disposable Git worktrees."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path("python-stack/tests/packaging-fixture")
ADAPTER = Path("python-stack/project_to_toml.py")
INPUTS = (
    Path("cue.mod/module.cue"), Path("python-stack/packaging.cue"), ADAPTER,
    *(FIXTURE / name for name in (
        "profile.cue", "pyproject.toml", "uv.lock", "factory_packaging_fixture.py",
    )),
)


def execute(*args, cwd, env=None, error=None):
    result = subprocess.run(
        args, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    if error is not None:
        assert result.returncode != 0 and error in result.stdout, result.stdout
    elif result.returncode != 0:
        raise RuntimeError(f"{args}:\n{result.stdout}")
    return result.stdout


def fingerprint(directory):
    return {
        file.relative_to(directory): hashlib.sha256(file.read_bytes()).digest()
        for file in directory.rglob("*") if file.is_file()
    }


def main():
    pins = json.loads((ROOT / "python-stack/tests/packaging-toolchain.json").read_text())
    assert execute("cue", "version", cwd=ROOT).splitlines()[0] == f"cue version v{pins['cue']}"
    assert execute("uv", "--version", cwd=ROOT).split()[1] == pins["uv"]
    assert sys.implementation.name == "cpython" and sys.version.split()[0] == pins["python"]
    with TemporaryDirectory(prefix="factory-packaging-") as temp:
        base = Path(temp)
        a, b = base / "a", base / "b"
        a.mkdir()
        for rel in INPUTS:
            (a / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, a / rel)
        execute("git", "init", "-q", cwd=a)
        execute("git", "add", ".", cwd=a)
        execute("git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "-c", "commit.gpgsign=false", "commit", "-qm", "Fixture inputs", cwd=a)
        execute("git", "worktree", "add", "--detach", str(b), cwd=a)

        # Preserve project configuration but exclude ambient uv settings and caches.
        env = {key: value for key, value in os.environ.items()
               if not key.startswith("UV_") and key not in {"VIRTUAL_ENV", "CONDA_PREFIX"}}
        env.update(UV_CACHE_DIR=str(base / "cache"), XDG_CONFIG_HOME=str(base / "config"),
                   XDG_CONFIG_DIRS=str(base / "system-config"))

        def project(tree, mode, path=FIXTURE, error=None):
            return execute(sys.executable, str(ADAPTER), mode, str(path),
                           cwd=tree, env=env, error=error)

        def uv(tree, *args, error=None):
            return execute("uv", *args, "--python", sys.executable, "--no-python-downloads",
                           cwd=tree / FIXTURE, env=env, error=error)

        manifest = a / FIXTURE / "pyproject.toml"
        original = manifest.read_bytes()
        project(a, "check")
        for _ in range(2):
            project(a, "generate")
            assert manifest.read_bytes() == original
        manifest.write_bytes(original + b"# drift\n")
        project(a, "check", error="generated TOML drift")
        assert manifest.read_bytes().endswith(b"# drift\n")
        project(a, "generate")

        project(a, "check", "../b", error="relative path")
        project(a, "check", str(FIXTURE).replace("/", "//", 1), error="relative path")
        (a / "alias").symlink_to(b / FIXTURE, target_is_directory=True)
        project(a, "generate", "alias", error="not a symlink")
        manifest.unlink()
        outside = b / FIXTURE / manifest.name
        manifest.symlink_to(outside)
        project(a, "generate", error="must not be a symlink")
        assert outside.read_bytes() == original
        manifest.unlink()
        project(a, "generate")

        profile = a / FIXTURE / "profile.cue"
        source = profile.read_text()
        for before, after, diagnostic in (
            ('version: "3.21"', 'version: "3.*"', "source."),
            ('version: "3.21"', 'version: "3.21oops"', "source.dependencies.0.version"),
            ('version: "3.21"', 'version: "3..21"', "source.dependencies.0.version"),
            ('"latest-qualified"', '"exception"', "incomplete value"),
            ('requiresPython: stack.#ValidationPython', 'requiresPython: string', "incomplete value"),
        ):
            assert before in source, before
            profile.write_text(source.replace(before, after, 1))
            project(a, "generate", error=diagnostic)
            assert manifest.read_bytes() == original
        for version in ("v1!2.3RC1.post2.dev3+local.4", "2.3-4"):
            profile.write_text(source.replace('version: "3.21"', f'version: "{version}"', 1))
            project(a, "generate")
            assert f"idna=={version}".encode() in manifest.read_bytes()
        profile.write_text(source)
        project(a, "generate")
        assert manifest.read_bytes() == original

        profile.write_text(source + '\ninvalidMember: stack.#UvResolutionProfile & {'
                           'mode: "workspace-member", member: "other", '
                           'workspace: members: ["declared"]}\n')
        project(a, "generate", error="_declared")
        profile.write_text('package fixture\nprofile: output: project: name: "bypass"\n')
        project(a, "generate", error="unresolved disjunction")
        assert manifest.read_bytes() == original
        profile.write_text(source)

        # A virtual project may not publish scripts or entry-point groups.
        start = source.index("\t\tbuild:")
        end = source.index("\t\tdependencies:")
        virtual = source[:start] + "\t\tbuild: null\n" + source[end:]
        for candidate, field in (
            (virtual, "_noScripts"),
            (virtual.replace('scripts: "factory-packaging-fixture": "factory_packaging_fixture:main"',
                             "scripts: {}").replace("entryPoints: {}",
                             'entryPoints: plugins: sample: "factory_packaging_fixture:main"'), "_noEntryPoints"),
        ):
            profile.write_text(candidate)
            project(a, "generate", error=field)
            assert manifest.read_bytes() == original
        profile.write_text(source)

        lock = a / FIXTURE / "uv.lock"
        original_lock = lock.read_bytes()
        uv(a, "lock", "--check")
        uv(a, "sync", "--locked")
        assert not (b / FIXTURE / ".venv").exists()
        uv(b, "sync", "--locked", "--offline")
        env_a, env_b = (tree / FIXTURE / ".venv" for tree in (a, b))
        for local in (env_a, env_b):
            assert execute(str(local / "bin/factory-packaging-fixture"), cwd=base).strip() == "factory.example"
            assert execute(str(local / "bin/python"), "-c", "import sys; print(sys.prefix)",
                           cwd=base).strip() == str(local)
        other_before = fingerprint(env_b)
        profile.write_text(source.replace('requiresPython: stack.#ValidationPython', 'requiresPython: ">=3.15.0"'))
        project(a, "generate")
        uv(a, "lock", "--check", error="needs to be updated")
        uv(a, "sync", "--locked", error="needs to be updated")
        assert lock.read_bytes() == original_lock
        assert fingerprint(env_b) == other_before

    print("Packaging qualification passed: projection, invalid inputs, locked/offline sync, worktree isolation")


if __name__ == "__main__":
    main()
