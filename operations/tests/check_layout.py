#!/usr/bin/env python3
"""Focused layout/privacy boundary checks with synthetic private identities."""
from __future__ import annotations

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
spec = importlib.util.spec_from_file_location("project_layout", ROOT / "operations/project_layout.py")
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)

counts = {"positive": 0, "adversarial": 0}


def accept(name, value, definition):
    try:
        adapter.vet(value, definition)
    except adapter.InvalidInput as error:
        raise AssertionError(f"valid case rejected: {name}") from error
    counts["positive"] += 1


def reject(name, operation):
    try:
        operation()
    except (adapter.InvalidInput, json.JSONDecodeError):
        counts["adversarial"] += 1
        return
    raise AssertionError(f"invalid case accepted: {name}")


def mutated(source, path, value):
    result = deepcopy(source)
    target = result
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return result


def reject_value(name, source, path, value, definition):
    invalid = mutated(source, path, value)
    reject(name, lambda: adapter.vet(invalid, definition))


def folder(project, value):
    project["rootFolder"] = value
    project["agentsPath"] = f"{value}/AGENTS.md"
    project["contractPath"] = f"{value}/contract.cue"
    project["current"].update({
        "entrypoints": "realized", "roots": [value],
        "contracts": [project["contractPath"]], "procedures": [project["agentsPath"]],
    })


layout = adapter.acquire()
accept("current public layout", layout, "#ProjectLayout")
adapter.project_public(layout, check=True)
assert adapter.public_json(layout) == adapter.public_json(deepcopy(layout))

for name, path, value in [
    ("unknown public field", ["bindings"], []),
    ("public identity mismatch", ["projects", "spaces", "id"], "other"),
    ("missing parent", ["projects", "spaces", "logicalParent"], "missing"),
    ("self parent", ["projects", "spaces", "logicalParent"], "spaces"),
    ("false physical completion", ["projects", "operations", "current", "roots"], ["elsewhere"]),
    ("missing realized procedure", ["projects", "operations", "current", "procedures"], []),
    ("unaccounted registered unit", ["candidates"], layout["candidates"][1:]),
    ("owned unit also candidate", ["projects", "operations", "unitRefs"], [layout["candidates"][0]["unitId"]]),
    ("duplicate candidate", ["candidates"], layout["candidates"] + [layout["candidates"][0]]),
    ("native identity in public text", ["projects", "operations", "title"], "page_space_fixture"),
    ("native identity in public path", ["projects", "operations", "current", "contracts"], ["private/page_space_fixture.cue"]),
    ("public coverage unknown field", ["coverage", "chatgptSpaces", "invented"], True),
    ("false repository total", ["coverage", "repositoryUnits", "total"], len(layout["registryUnits"]) + 1),
]:
    reject_value(name, layout, path, value, "#ProjectLayout")

collision = deepcopy(layout)
folder(collision["projects"]["operations"], "monitoring")
reject("duplicate canonical folder", lambda: adapter.vet(collision, "#ProjectLayout"))

for bad in ["nested/project", "../escape", "/absolute", "g-p-fixture", "libfile-fixture"]:
    invalid = deepcopy(layout)
    folder(invalid["projects"]["operations"], bad)
    reject("unsafe or private canonical folder", lambda: adapter.vet(invalid, "#ProjectLayout"))

cycle = deepcopy(layout)
cycle["projects"]["spaces"].update(logicalParent="python-stack", depth=2)
cycle["projects"]["python-stack"].update(logicalParent="spaces", depth=2)
reject("parent cycle", lambda: adapter.vet(cycle, "#ProjectLayout"))

# These homes are organizational entrypoints, not inferred domain implementations.
# Their constrained instances must preserve the shared qualification boundary.
for project_id in ["compute", "mobile", "term"]:
    qualification = adapter.decode(adapter.cue("export", f"./{project_id}", "-e", "qualification"))
    accept(f"{project_id} qualification home", qualification, "#QualificationHome")
    assert qualification["projectId"] == project_id

for name, path, value in [
    ("unreviewed scope promoted", ["scope", "status"], "resolved"),
    ("adjacent material promoted to authority", ["authority", "status"], "resolved"),
    ("unverified implementation promoted", ["implementation", "status"], "implemented"),
    ("domain execution admitted by instance", ["domainWork"], "admitted"),
    ("unknown authority binding", ["authority", "path"], "python-stack/contract.cue"),
    ("missing qualification evidence requirements", ["scope", "requiredEvidence"], []),
    ("private identity in qualification evidence", ["scope", "requiredEvidence"], ["g-p-fixture-private"]),
]:
    reject_value(name, qualification, path, value, "#QualificationHome")

partial = {
    "apiVersion": "factory.project-bindings/v1",
    "scope": "admitted-factory-and-observed-native-projects",
    "accountKey": "synthetic-fixture-account", "workspaceKey": None,
    "observedAt": "2026-12-04T00:00:00Z", "reconciliation": "partial",
    "coverage": {
        key: {
            "status": "not-observed", "method": "none", "paginationExhausted": False,
            "unresolved": 0, "total": None, "reason": "Synthetic unobserved fixture.",
        }
        for key in ["chatgptProjects", "chatgptSpaces"]
    },
    "bindings": [
        {"projectId": key, "state": "unbound", "reason": "Synthetic fixture, no authenticated reads."}
        for key in sorted(layout["projects"])
    ],
    "nativeProjects": [],
}
accept("honest partial bindings", {"layout": layout, "private": partial}, "#PrivateEvaluation")
candidate = deepcopy(partial)
candidate["bindings"][0].update(
    state="candidate", candidateSpaceIds=["page_space_fixture_a", "page_space_fixture_b"],
)
accept("unresolved candidates", {"layout": layout, "private": candidate}, "#PrivateEvaluation")

# This positive example declares a synthetic layout. Only adapter.acquire()
# can establish filesystem realization of the actual repository at execution.
realized = deepcopy(layout)
for project in realized["projects"].values():
    folder(project, project["rootFolder"])
complete = deepcopy(partial)
complete["reconciliation"] = "complete"
complete["coverage"] = {
    key: {
        "status": "complete", "method": "exhaustive", "paginationExhausted": True,
        "unresolved": 0, "total": len(layout["projects"]),
    }
    for key in ["chatgptProjects", "chatgptSpaces"]
}
complete["bindings"] = [
    {
        "projectId": key, "state": "verified",
        "spaceId": f"page_space_fixture_{index}", "rootPageId": f"page_{index:032x}",
        "observedAt": "2026-12-04T00:00:00Z",
        "evidence": {
            "spaceRead": "synthetic-space-read", "rootAssociationRead": "synthetic-root-read",
        },
    }
    for index, key in enumerate(sorted(layout["projects"]), start=1)
]
complete["nativeProjects"] = [
    {
        "chatgptProjectId": f"g-p-fixture-{index}", "projectId": key, "state": "mapped",
        "observedAt": "2026-12-04T00:00:00Z",
        "evidence": {"projectRead": "synthetic-project-read", "mappingRead": "synthetic-mapping-read"},
    }
    for index, key in enumerate(["monitoring", "oss-landscapes"], start=1)
]
complete["coverage"]["chatgptProjects"]["total"] = len(complete["nativeProjects"])
evaluation = {"layout": realized, "private": complete}
accept("complete scope with Factory homes lacking native Projects", evaluation, "#PrivateEvaluation")

unmapped = {
    "chatgptProjectId": "g-p-fixture-unresolved", "state": "unmapped",
    "observedAt": "2026-12-04T00:00:00Z",
    "evidence": {"projectRead": "synthetic-project-read"},
    "reason": "Observed native scope awaiting explicit Factory admission.",
}
enumerated = deepcopy(evaluation)
enumerated["private"]["reconciliation"] = "partial"
enumerated["private"]["nativeProjects"].append(unmapped)
enumerated["private"]["coverage"]["chatgptProjects"]["total"] += 1
accept("complete enumeration with incomplete mapping", enumerated, "#PrivateEvaluation")
reject_value("unmapped Project blocks reconciliation", enumerated,
             ["private", "reconciliation"], "complete", "#PrivateEvaluation")
reject_value("unmapped census row cannot claim owner", enumerated,
             ["private", "nativeProjects", 2, "projectId"], "operations", "#PrivateEvaluation")

private_cases = [
    ("unknown private field", ["private", "publicOutput"], "forbidden"),
    ("unknown binding field", ["private", "bindings", 0, "invented"], True),
    ("unknown project reference", ["private", "bindings", 0, "projectId"], "unknown"),
    ("duplicate public owner", ["private", "bindings", 1, "projectId"], complete["bindings"][0]["projectId"]),
    ("duplicate Space owner", ["private", "bindings", 1, "spaceId"], complete["bindings"][0]["spaceId"]),
    ("legacy native Project field on Space binding", ["private", "bindings", 0, "chatgptProjectId"], "g-p-fixture"),
    ("duplicate root owner", ["private", "bindings", 1, "rootPageId"], complete["bindings"][0]["rootPageId"]),
    ("Space confused with Project", ["private", "nativeProjects", 0, "chatgptProjectId"], "page_space_fixture"),
    ("duplicate native Project identity", ["private", "nativeProjects", 1, "chatgptProjectId"], complete["nativeProjects"][0]["chatgptProjectId"]),
    ("duplicate mapped Factory owner", ["private", "nativeProjects", 1, "projectId"], complete["nativeProjects"][0]["projectId"]),
    ("native mapping to unadmitted project", ["private", "nativeProjects", 0, "projectId"], "unadmitted"),
    ("unknown census field", ["private", "nativeProjects", 0, "invented"], True),
    ("missing native read receipt", ["private", "nativeProjects", 0, "evidence"], {"mappingRead": "synthetic-mapping-read"}),
    ("missing mapping evidence", ["private", "nativeProjects", 0, "evidence"], {"projectRead": "synthetic-project-read"}),
    ("Page confused with Space", ["private", "bindings", 0, "spaceId"], "page_" + "0" * 32),
    ("Space confused with Page", ["private", "bindings", 0, "rootPageId"], "page_space_fixture"),
    ("invalid observation timestamp", ["private", "bindings", 0, "observedAt"], "yesterday"),
    ("missing authenticated-read declaration", ["private", "bindings", 0, "evidence"], {}),
    ("missing admitted binding", ["private", "bindings"], complete["bindings"][1:]),
    ("pending physical migration", ["layout", "projects", "spaces", "current", "entrypoints"], "pending"),
    ("bounded search claimed complete", ["private", "coverage", "chatgptProjects", "method"], "bounded-search"),
    ("pagination still open", ["private", "coverage", "chatgptSpaces", "paginationExhausted"], False),
    ("unresolved acquisition", ["private", "coverage", "chatgptSpaces", "unresolved"], 1),
    ("unknown complete total", ["private", "coverage", "chatgptProjects", "total"], None),
    ("complete native census undercount", ["private", "coverage", "chatgptProjects", "total"], len(complete["nativeProjects"]) - 1),
    ("complete native census omitted row", ["private", "coverage", "chatgptProjects", "total"], len(complete["nativeProjects"]) + 1),
    ("too few observed Spaces", ["private", "coverage", "chatgptSpaces", "total"], len(complete["bindings"]) - 1),
    ("partial acquisition claimed reconciled", ["private", "coverage"], partial["coverage"]),
    ("nonverified binding claimed reconciled", ["private", "bindings", 0], partial["bindings"][0]),
]
for name, path, value in private_cases:
    reject_value(name, evaluation, path, value, "#PrivateEvaluation")

reject("duplicate JSON keys", lambda: adapter.decode('{"bindings": [], "bindings": []}'))
reject("private marker egress", lambda: adapter.public_json({"note": "page_space_fixture_private"}))
before = {p: p.read_bytes() for p in [adapter.DOMAIN / "README.md", adapter.DOMAIN / "project-layout.json"]}
result = adapter.validate_private(layout, json.dumps(partial))
assert result["valid"] and not result["publicFilesWritten"] and not result["nativeOperationsPerformed"]
assert result["observedNativeProjects"] == 0 and result["mappedNativeProjects"] == 0
assert not adapter.PRIVATE_MARKER.search(json.dumps(result))
assert all(path.read_bytes() == data for path, data in before.items())
counts["positive"] += 1

with tempfile.TemporaryDirectory(prefix="layout-boundary-test-") as tmp:
    root = Path(tmp) / "repo"
    root.mkdir()
    (root / "real").mkdir()
    (root / "real/contract.cue").write_text("package fixture\n")
    (root / "link").symlink_to(root / "real", target_is_directory=True)
    (root / "outside").symlink_to(Path(tmp), target_is_directory=True)
    assert adapter.checked_path("real/contract.cue", "file", root=root).is_file()
    for bad in ["", ".", "../outside", "real/../real", "/absolute", "real//contract.cue",
                "real/missing", "link/contract.cue", "outside/repo/real/contract.cue"]:
        reject("filesystem path escape/missing/symlink", lambda: adapter.checked_path(bad, "file", root=root))
    private_path = Path(tmp) / "private.json"
    secret = "page_space_fixture_private"
    private_path.write_text(json.dumps({"unknown": secret}))
    command = [sys.executable, str(adapter.DOMAIN / "project_layout.py"),
               "validate-bindings", str(private_path)]
    failed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    assert failed.returncode == 1 and secret not in failed.stdout + failed.stderr
    assert all(path.read_bytes() == data for path, data in before.items())
    counts["positive"] += 1

    original_root, original_domain = adapter.ROOT, adapter.DOMAIN
    adapter.ROOT, adapter.DOMAIN = root, root / "operations"
    adapter.DOMAIN.mkdir()
    sentinel = Path(tmp) / "outside-sentinel.md"
    sentinel.write_text("preserve outside content")
    (adapter.DOMAIN / "README.md").symlink_to(sentinel)
    try:
        reject("symlinked public output write", lambda: adapter.project_public(layout))
        assert not (adapter.DOMAIN / "project-layout.json").exists()
        (adapter.DOMAIN / "project-layout.json").write_text(adapter.public_json(layout))
        reject("symlinked public output check", lambda: adapter.project_public(layout, check=True))
        assert sentinel.read_text() == "preserve outside content"
        (adapter.DOMAIN / "README.md").unlink()
        adapter.project_public(layout)
        adapter.project_public(layout, check=True)
        counts["positive"] += 1
    finally:
        adapter.ROOT, adapter.DOMAIN = original_root, original_domain

print(f"project layout: {counts['positive']} positive and {counts['adversarial']} adversarial cases passed")
