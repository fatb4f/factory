#!/usr/bin/env python3
"""Project CUE-owned public layout; validate private bindings without projecting them."""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = ROOT / "operations"
PRIVATE_MARKER = re.compile(r"page_space_|g-p-|libfile[_-]|page_[a-f0-9]{32}")


class InvalidInput(ValueError):
    """A source declaration or filesystem precondition failed."""


def decode(raw: str) -> dict:
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise InvalidInput("duplicate JSON object key")
            result[key] = value
        return result

    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise InvalidInput("expected a JSON object")
    return value


def cue(*args: str) -> str:
    result = subprocess.run(
        ["cue", *args], cwd=ROOT, capture_output=True, text=True, timeout=30,
        check=False,
    )
    if result.returncode:
        raise InvalidInput(result.stderr.strip() or "CUE validation failed")
    return result.stdout


def vet(value: dict, definition: str, *, private: bool = False) -> None:
    """CUE owns semantic validation; private errors must not disclose values."""
    with tempfile.TemporaryDirectory(prefix="factory-project-layout-") as tmp:
        source = Path(tmp) / "input.json"
        source.write_text(json.dumps(value), encoding="utf-8")
        try:
            cue(
                "vet", "-c", str(DOMAIN / "contract.cue"),
                str(DOMAIN / "private-bindings.cue"), str(source),
                "-d", definition,
            )
        except InvalidInput as error:
            if private:
                raise InvalidInput("private bindings failed CUE validation") from None
            raise error


def checked_path(name: str, kind: str, *, root: Path = ROOT, allow_missing: bool = False) -> Path:
    """Require a real repository path, rejecting traversal and symlink ancestors."""
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or "\\" in name
            or any(part in {"", ".", ".."} for part in name.split("/"))):
        raise InvalidInput("invalid repository path")
    base = root.resolve(strict=True)
    target = base
    for part in path.parts:
        target = target / part
        if target.is_symlink():
            raise InvalidInput("repository descriptors cannot use symlinks")
    try:
        resolved = target.resolve(strict=not allow_missing)
        resolved.relative_to(base)
        if allow_missing and not resolved.exists():
            if kind != "file" or not resolved.parent.is_dir():
                raise InvalidInput("output requires an existing repository directory")
            return resolved
    except (OSError, ValueError) as error:
        raise InvalidInput("repository descriptor is missing or escapes the root") from error
    if not (resolved.is_dir() if kind == "dir" else resolved.is_file()):
        raise InvalidInput("repository descriptor has the wrong file type")
    return resolved


def public_json(layout: dict) -> str:
    encoded = json.dumps(layout, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if PRIVATE_MARKER.search(encoded):
        raise InvalidInput("native account identities cannot enter public projections")
    return encoded


def check_layout_paths(layout: dict, *, root: Path = ROOT) -> None:
    """Verify group and project realization against the actual repository."""
    homes = [(group, "groupFolder") for group in layout["groups"].values()]
    homes += [(project, "projectPath") for project in layout["projects"].values()]
    for home, path_field in homes:
        current = home["current"]
        for path in current["roots"]:
            checked_path(path, "dir", root=root)
        for path in current["contracts"] + current["procedures"]:
            checked_path(path, "file", root=root)
        if current["entrypoints"] == "realized":
            checked_path(home[path_field], "dir", root=root)
            checked_path(home["agentsPath"], "file", root=root)
            checked_path(home["contractPath"], "file", root=root)
    for candidate in layout["candidates"]:
        checked_path(candidate["currentRoot"], "dir", root=root)


def acquire() -> dict:
    layout = decode(cue("export", ".", "-e", "projectLayout", "--out", "json"))
    public_json(layout)
    check_layout_paths(layout)
    return layout


def markdown(layout: dict) -> str:
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ")

    lines = [
        "# Factory project layout", "",
        "Generated from `project-layout.cue` by `operations/project_layout.py`. "
        "Edit the constrained instance and regenerate.", "",
        "Each admitted project has one canonical directory and requires one "
        "canonical ChatGPT Space. Native identity and verification remain in a "
        "separate private input; this public projection does not establish a binding.", "",
        "## Organizational groups", "",
        "Groups organize canonical project homes and Factory navigation. They are "
        "not projects and receive no canonical Space or native Project binding. "
        "Membership is derived from each project's logical parent.", "",
        "| Group | Canonical folder | Member projects | Entrypoints |",
        "| --- | --- | --- | --- |",
    ]
    for key, group in sorted(layout["groups"].items()):
        members = ", ".join(sorted(project_id for project_id, project in layout["projects"].items()
                                   if project["logicalParent"] == key)) or "none"
        lines.append(f"| {cell(key)} | `{group['groupFolder']}/` | {cell(members)} | "
                     f"{group['current']['entrypoints']} |")
    lines += [
        "",
        "## Admitted projects", "",
        "An admitted group's direct member projects live under its folder. "
        "Project-to-project hierarchy remains logical, with top-level homes. `realized` "
        "means the listed entrypoints exist; it does not relocate delegated semantic "
        "authority or imply a verified native binding.", "",
        "| Project | Logical parent | Canonical folder | Entrypoints | Current CUE authority / entrypoints |",
        "| --- | --- | --- | --- | --- |",
    ]
    for key, project in sorted(layout["projects"].items()):
        current = project["current"]
        paths = ", ".join(f"`{path}`" for path in current["contracts"])
        lines.append(f"| {cell(key)} | {cell(project['logicalParent'])} | "
                     f"`{project['projectPath']}/` | {current['entrypoints']} | {paths} |")
    lines += ["", "### Physical state and authority", ""]
    for key, project in sorted(layout["projects"].items()):
        lines.append(f"- **{key}:** {project['current']['reason']}")
    lines += [
        "", "## Registry candidates", "",
        "These registered units are accounted for without automatically admitting "
        "them as distinct ChatGPT Projects. Their existing task agents and schedules "
        "retain their authority. Admission requires explicit evidence and a unique "
        "canonical folder.", "",
        "| Registered unit | Current physical root | Admission |",
        "| --- | --- | --- |",
    ]
    for candidate in sorted(layout["candidates"], key=lambda row: row["unitId"]):
        lines.append(f"| `{candidate['unitId']}` | `{candidate['currentRoot']}` | candidate |")
    lines += ["", "## Inventory coverage", "",
              "| Surface | Status | Total |", "| --- | --- | --- |"]
    for name, coverage in sorted(layout["coverage"].items()):
        total = "unknown" if coverage["total"] is None else str(coverage["total"])
        lines.append(f"| {name} | {coverage['status']} | {total} |")
    lines += [
        "", f"The projection contains {len(layout['groups'])} organizational groups, "
        f"{len(layout['projects'])} admitted projects, "
        f"{len(layout['candidates'])} candidates, {len(layout['registryUnits'])} registered "
        f"units, and {len(layout['registryTasks'])} registered tasks. These are repository "
        "counts, not a native Project or Space census.", "",
        "## Private reconciliation", "",
        "`private-bindings.cue` validates a private account-scoped input. Every admitted "
        "Factory project requires realized entrypoints and one verified, unique Space "
        "binding for complete reconciliation; group entrypoints must also be realized. "
        "Groups cannot be binding owners. A native ChatGPT Project association is "
        "optional for a Factory home; observed native Projects are enumerated separately "
        "and must each map to one admitted Factory project before reconciliation can "
        "be complete. Both enumeration surfaces must be complete, with exhausted "
        "pagination and no acquisition gaps; the native Project total must equal its "
        "census row count. Registry candidates are not silently admitted or discarded.", "",
        "The validator checks declarations and emits aggregate status only. It does "
        "not authenticate receipts, perform native operations, change permissions, "
        "run schedules, or establish archived-chat/content disposition coverage.", "",
        "## Reproduce", "", "```sh",
        "python3 operations/project_layout.py project",
        "python3 operations/project_layout.py project --check",
        "python3 operations/tests/check_layout.py",
        "python3 operations/project_layout.py validate-bindings /private/bindings.json",
        "```", "",
        "Use the repository CUE version. Keep private instances outside Git. See "
        "[AGENTS.md](AGENTS.md) for procedures and [design.md](design.md) for authority "
        "boundaries, migration states, and reconciliation scope.", "",
    ]
    return "\n".join(lines)


def project_public(layout: dict, *, check: bool = False) -> None:
    outputs = {DOMAIN / "project-layout.json": public_json(layout),
               DOMAIN / "README.md": markdown(layout)}
    # Validate every output before writing any file. A generated leaf is no
    # exception to descriptor path safety, including on first generation.
    checked = [
        (checked_path(path.relative_to(ROOT).as_posix(), "file", root=ROOT,
                      allow_missing=not check), expected)
        for path, expected in outputs.items()
    ]
    for path, expected in checked:
        if check:
            if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                raise InvalidInput(f"generated projection is stale: {path.relative_to(ROOT)}")
        else:
            path.write_text(expected, encoding="utf-8")


def validate_private(layout: dict, raw: str) -> dict:
    try:
        private = decode(raw)
        vet({"layout": layout, "private": private}, "#PrivateEvaluation", private=True)
    except (ValueError, OSError, subprocess.SubprocessError):
        raise InvalidInput("private bindings failed validation; inspect the input locally") from None
    return {
        "valid": True, "scope": private["scope"],
        "reconciliation": private["reconciliation"],
        "admittedProjects": len(layout["projects"]),
        "verifiedBindings": sum(row["state"] == "verified" for row in private["bindings"]),
        "observedNativeProjects": len(private["nativeProjects"]),
        "mappedNativeProjects": sum(row["state"] == "mapped" for row in private["nativeProjects"]),
        "publicFilesWritten": False, "nativeOperationsPerformed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    project = commands.add_parser("project")
    project.add_argument("--check", action="store_true")
    private = commands.add_parser("validate-bindings")
    private.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        layout = acquire()
        if args.command == "project":
            project_public(layout, check=args.check)
            print("public project layout is current" if args.check else "projected public project layout")
        else:
            try:
                raw = args.input.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                raise InvalidInput("private input could not be read") from None
            print(json.dumps(validate_private(layout, raw), sort_keys=True))
    except (InvalidInput, OSError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
