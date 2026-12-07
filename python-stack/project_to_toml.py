"""Project a concrete independent CUE profile with the native TOML encoder."""

import argparse
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile


CONSTRAINT = b'''import stack "github.com/fatb4f/factory/python-stack:pythonstack"
profile: stack.#IndependentPyproject
'''


def run(mode: str, module: Path, project: str) -> None:
    root = module.resolve(strict=True)
    relative = Path(project)
    if (relative.is_absolute() or not relative.parts or ".." in relative.parts
            or relative.as_posix() != project):
        raise ValueError("project must be a relative path inside the CUE module")
    directory = (root / relative).resolve(strict=True)
    if directory != root / relative or not directory.is_dir():
        raise ValueError("project must be a real directory, not a symlink")
    target = directory / "pyproject.toml"
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError("pyproject.toml must not be a symlink or special file")
    for source in directory.glob("*.cue"):
        if source.is_symlink() or not source.is_file():
            raise ValueError("project CUE inputs must be regular files")
    package = "./" + relative.as_posix()
    subprocess.run(["cue", "vet", "-c", package, "-"], input=CONSTRAINT, cwd=root, check=True)
    rendered = subprocess.check_output(
        ["cue", "export", package, "-", "-e", "profile.output", "--out", "toml"],
        input=CONSTRAINT, cwd=root
    )
    if mode == "check":
        if not target.exists() or target.read_bytes() != rendered:
            raise ValueError(f"generated TOML drift: {target}")
    else:
        # Replace the output rather than writing through links to existing files.
        with NamedTemporaryFile(dir=directory, delete=False) as output:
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
    parser.add_argument("project", help="module-relative project directory")
    parser.add_argument("--module", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        run(args.mode, args.module, args.project)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
