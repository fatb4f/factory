"""Validate CUE packaging profiles and project them with CUE's TOML encoder."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile


IMPORT = 'import stack "github.com/fatb4f/factory/python-stack:pythonstack"\n'


def directory(root: Path, project: str) -> Path:
    relative = Path(project)
    if (relative.is_absolute() or not relative.parts or ".." in relative.parts
            or relative.as_posix() != project):
        raise ValueError("project must be a relative path inside the CUE module")
    path = (root / relative).resolve(strict=True)
    if path != root / relative or not path.is_dir():
        raise ValueError("project must be a real directory, not a symlink")
    for source in path.glob("*.cue"):
        if source.is_symlink() or not source.is_file():
            raise ValueError("project CUE inputs must be regular files")
    return path


def render(root, project, members):
    if project == ".":
        path, package, expression = root, "./python-stack:pythonstack", "factoryRoot.output"
        constraint = b""
    else:
        path = directory(root, project)
        package, expression = "./" + project, "profile.output"
        rule = "stack.#IndependentPyproject"
        if project in members:
            rule = f"stack.#FactoryMember & {{resolution: member: {json.dumps(project)}}}"
            if (path / "uv.lock").exists() or (path / "uv.lock").is_symlink():
                raise ValueError(f"workspace member must use the root lock: {path}")
        constraint = (IMPORT + "profile: " + rule + "\n").encode()

    target = path / "pyproject.toml"
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError("pyproject.toml must not be a symlink or special file")
    if (path / "uv.toml").exists() or (path / "uv.toml").is_symlink():
        raise ValueError(f"uv.toml would override projected configuration: {path}")
    inputs = [package, "-"] if constraint else [package]
    subprocess.run(["cue", "vet", "-c", *inputs], input=constraint, cwd=root, check=True)
    rendered = subprocess.check_output(
        ["cue", "export", *inputs, "-e", expression, "--out", "toml"],
        input=constraint, cwd=root
    )
    return target, rendered


def run(mode: str, module: Path, project: str | None) -> None:
    root = module.resolve(strict=True)
    stack = directory(root, "python-stack")
    members, independent = [], []
    if (stack / "rollout.cue").exists():
        topology = json.loads(subprocess.check_output(
            ["cue", "export", "./python-stack:pythonstack", "-e", "factoryWorkspace"], cwd=root))
        members, independent = topology["members"], topology["exclude"]
    elif project in (None, "."):
        raise ValueError("missing Factory workspace definition")
    projects = [project]
    if project in (None, "."):
        projects = [".", *members]
        if project is None:
            projects.extend(independent)
    # Validate the entire selection before replacing any manifest.
    outputs = [render(root, name, members) for name in projects]
    for target, rendered in outputs:
        if mode == "check":
            if not target.exists() or target.read_bytes() != rendered:
                raise ValueError(f"generated TOML drift: {target}")
            continue
        with NamedTemporaryFile(dir=target.parent, delete=False) as output:
            temporary = Path(output.name)
        try:
            temporary.write_bytes(rendered)
            temporary.chmod(0o644)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("generate", "check"))
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("project", nargs="?", help="module-relative project or . for the workspace")
    selection.add_argument("--all", action="store_true", help="workspace and independent projects")
    parser.add_argument("--module", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        run(args.mode, args.module, args.project)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
