"""Exercise real registration, schedule projection and run admission offline."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PROFILE = "contracts/workers/upstream-monitor/profiles_oss_landscapes/contract.cue"
COVERAGE = Path("monitoring/oss-landscapes")
counts = [0, 0]


def run(*args, valid=True, cwd=ROOT):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=30)
    assert (result.returncode == 0) == valid, (args, result.stdout, result.stderr)
    counts[int(not valid)] += 1
    return result.stdout


def main(tmp):
    plan = json.loads(run("cue", "export", ".", "-e", "landscapeSchedule"))
    assert plan == json.loads((ROOT / COVERAGE / "schedule.json").read_text())
    profile = json.loads(run("cue", "export", PROFILE, "-e", "profile"))
    assert (ROOT / profile["reportTemplate"]).is_file()
    assert plan["task"]["id"] == profile["task"]
    standards = json.loads(run("cue", "export", ".", "-e", "securityStandards"))
    catalog = json.loads(run("cue", "export", ".", "-e", "monitoringCatalog"))
    leaf, = [row for row in catalog["leaves"] if row["id"] == "security-standards"]
    assert leaf["taskRefs"] == [plan["task"]["id"]]
    assert set(standards) == {"mitre", "nist", "owasp", "oasis-open", "misp"}
    for scope, record in standards.items():
        assert record == plan["landscapes"][scope]
        assert f"security-standards-{scope}" in record["requests"]
        folder = f"monitoring/security-standards/{scope}"
        assert folder in leaf["content"] and (ROOT / folder / "README.md").is_file()
    key, entry = next(iter(plan["landscapes"].items()))

    def vet(data, valid=False, definition="#Schedule"):
        path = tmp / "input.json"
        path.write_text(json.dumps(data))
        run("cue", "vet", "-c", "." if definition.startswith("#Landscape") else PROFILE, str(path),
            "-d", definition, valid=valid)

    scopes_file = tmp / "scopes.json"
    for change in ({"requests": ["unrelated"]}, {"id": "nist"}):
        broken = deepcopy(standards)
        broken["mitre"].update(change)
        scopes_file.write_text(json.dumps(broken))
        run("cue", "vet", "-c", "./monitoring/security-standards", str(scopes_file),
            "-d", "#Scopes", valid=False)
    vet(plan, True)
    for change in ({"enabled": False}, {"cadence": {"frequency": "hourly"}},
                   {"agent": "other/.agents/AGENTS.md"}, {"authority": "other/contract.cue"}):
        vet({**plan, "task": {**plan["task"], **change}})
    vet({**plan, "landscapes": {}})
    for change in ({"id": "different"}, {"requests": []}, {"sources": []},
                   {"sources": ["http://example.org/project"]}, {"unmanaged": True}):
        vet({**plan, "landscapes": {key: {**entry, **change}}})

    data = {
        "schedule": plan, "run_id": "20261205T000000Z", "authority_revision": "a" * 40,
        "terminal_state": "coverage_gap",
        "results": {i: {"registration": r, "status": "coverage_gap", "reason": "fixture"}
                    for i, r in plan["landscapes"].items()},
    }
    vet(data, True, "#LandscapeRun")
    vet({**data, "terminal_state": "terminal_success"}, False, "#LandscapeRun")
    missing = deepcopy(data)
    del missing["results"][key]
    vet(missing, False, "#LandscapeRun")
    for i, r in plan["landscapes"].items():
        data["results"][i] = {
            "registration": r, "status": "baseline",
            "observations": [{"source": source, "channel": channel, "status": "resolved",
                              "evidence": [source]} for source in r["sources"] for channel in profile["channels"]],
            "snapshot": {"schemaVersion": "1.0.0", "id": i, "name": r["title"],
                         "scope": [i], "observedAt": "2026-12-05T00:00:00Z", "projects": [
                             {"id": "example", "name": "Example", "developments": []}],
                         "monitoring": {"status": "registered", "reference": f"{COVERAGE}/{i}/registration.json"}},
        }
    data["terminal_state"] = "terminal_success"
    vet(data, True, "#LandscapeRun")
    receipt = {"request": entry["requests"][0], "snapshot": data["results"][key]["snapshot"]}
    vet(receipt, True, "#LandscapeReview")
    vet({**receipt, "request": "unregistered-review"}, False, "#LandscapeReview")
    vet({**receipt, "snapshot": {**receipt["snapshot"], "id": "unregistered-scope"}},
        False, "#LandscapeReview")
    for mutate in (lambda x: x.update(status="unchanged"),
                   lambda x: x["snapshot"].update(projects=[]),
                   lambda x: x["observations"].pop(),
                   lambda x: x["observations"][0].update(status="unresolved"),
                   lambda x: x["snapshot"]["monitoring"].update(reference="wrong")):
        bad = deepcopy(data)
        mutate(bad["results"][key])
        vet(bad, False, "#LandscapeRun")

    # Copy only CUE dependencies, adapters and public registrations. Other
    # catalog targets need to exist, but their contents are never consumed.
    repo = tmp / "repo"
    for path in [*ROOT.glob("*.cue"), ROOT / "cue.mod/module.cue",
                 ROOT / "scripts/landscape_registration.py", ROOT / "scripts/project_monitoring_catalog.py",
                 *ROOT.glob("contracts/*.cue"), *ROOT.glob("contracts/architecture/*.cue"),
                 *ROOT.glob("contracts/workers/upstream-monitor/*.cue"), ROOT / PROFILE,
                 *ROOT.glob("oss-landscapes/contracts/*.cue"), *ROOT.glob("operations/*.cue"),
                 *ROOT.glob("security/*.cue"), ROOT / COVERAGE / "coverage.cue",
                 ROOT / "monitoring/security-standards/contract.cue",
                 *(ROOT / COVERAGE).glob("*/registration.json")]:
        dest = repo / path.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    for leaf in json.loads((ROOT / "monitoring/catalog.json").read_text())["leaves"]:
        for name in leaf["content"] + leaf["procedures"] + leaf["authorities"]:
            target = repo / name
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                if (ROOT / name).is_dir():
                    target.mkdir()
                else:
                    target.touch()

    def add(scope="example-scope", request="example-request", title="Example scope", valid=True):
        run("python3", "scripts/landscape_registration.py", scope, "--request", request,
            "--title", title, "--source", "https://example.org/example", cwd=repo, valid=valid)

    add()
    output = repo / COVERAGE / "schedule.json"
    first = output.read_bytes()
    add()
    assert first == output.read_bytes()
    add(request="second-review")
    assert json.loads(output.read_text())["landscapes"]["example-scope"]["requests"] == [
        "example-request", "second-review"]
    add("another", title="Another", valid=False)
    add("another", "third", "EXAMPLE SCOPE", valid=False)
    add("../escape", "third", "Escape", valid=False)
    add(title="Reassigned", valid=False)
    assert not (repo / "monitoring/escape").exists()
    check = ("python3", "scripts/project_monitoring_catalog.py", "--check")
    run(*check, cwd=repo)
    output.write_bytes(first)
    run(*check, cwd=repo, valid=False)
    run("python3", "scripts/project_monitoring_catalog.py", cwd=repo)
    orphan = repo / COVERAGE / "orphan"
    orphan.mkdir()
    run(*check, cwd=repo, valid=False)
    orphan.rmdir()
    orphan.symlink_to(repo / COVERAGE / key, target_is_directory=True)
    run(*check, cwd=repo, valid=False)
    print(f"OSS coverage: {counts[0]} positive and {counts[1]} adversarial cases passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(Path(tmp))
