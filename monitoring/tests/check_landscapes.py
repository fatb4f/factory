"""Exercise real registration, schedule projection and run admission offline."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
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


def check_portal(data, vet, evidence):
    scope = json.loads(run("cue", "export", "./oss-landscapes/contracts", "-e", "portalScope"))
    result = data["results"][scope["id"]]
    registration = result["registration"]
    request = "portal-networking-upstreams"
    assert request in registration["requests"]
    sources = {url.rsplit("/", 1)[1].lower(): url for url in registration["sources"]}
    assert len(sources) == len(registration["sources"]) == 9
    assert set(scope["projects"]) == {
        "portal", "openwrt", "tor", "arti", "wireguard", "modemmanager", "pyroute2", "stem"}
    projects = []
    assessments = {}
    for key, spec in scope["projects"].items():
        repo = sources["wireguard-tools" if key == "wireguard" else key]
        finding = {"summary": "Synthetic observation", "evidence": [{**evidence, "url": repo}]}
        projects.append({"id": key, "name": spec["name"], "repository": repo, "developments": [],
                         "compatibility": {"classification": "unknown", "rationale": "Fixture only",
                                           "confidence": "low", "evidence": finding["evidence"]}})
        assessments[key] = {
            "maintenance": {**finding, "status": "historical" if key == "portal" else "unknown"},
            "security": finding, "interfaces": deepcopy(finding), "changes": [],
            "pythonImpact": "No adapter tested",
        }
    assessments["wireguard"]["linuxRepository"] = sources["wireguard-linux"]
    result["snapshot"]["projects"] = projects
    result["portal"] = {"version": "1.0.0", "projects": assessments}
    receipt = {"request": request, "snapshot": result["snapshot"], "portal": result["portal"]}
    vet(receipt, True, "#LandscapeReview")
    for change in (
        lambda ps, a: ps.pop(),
        lambda ps, a: ps.append(ps[0]),
        lambda ps, a: ps[0].update(repository=ps[1]["repository"]),
        lambda ps, a: ps[0].update(repository="https://example.org/" + ps[0]["id"]),
        lambda ps, a: ps[0].pop("compatibility"),
        lambda ps, a: a.pop("arti"),
        lambda ps, a: a["portal"]["maintenance"].update(status="active"),
        lambda ps, a: a["stem"]["security"].update(evidence=[]),
        lambda ps, a: a["modemmanager"]["interfaces"]["evidence"][0].update(observedAt="undated"),
        lambda ps, a: a["pyroute2"].update(pythonImpact=" "),
        lambda ps, a: a["wireguard"].update(linuxRepository="https://example.org/wireguard-linux"),
    ):
        bad = deepcopy(receipt)
        change(bad["snapshot"]["projects"], bad["portal"]["projects"])
        vet(bad, False, "#LandscapeReview")

    comparison = deepcopy(data)
    row = comparison["results"][scope["id"]]
    row.update(status="changed", baselineRun="20261128T000000Z")
    row["portal"]["projects"]["tor"]["changes"] = ["security", "interfaces"]
    vet(comparison, True, "#LandscapeRun")
    row["status"] = "unchanged"
    vet(comparison, False, "#LandscapeRun")
    row["portal"]["projects"]["tor"]["changes"] = []
    vet(comparison, True, "#LandscapeRun")
    row["observations"].pop()
    vet(comparison, False, "#LandscapeRun")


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
    # Synthetic declarations exercise the scope boundary, never live findings.
    scope = json.loads(run("cue", "export", "./oss-landscapes/contracts", "-e", "trainingScope"))
    training_id = scope["id"]
    review = data["results"][training_id]
    sources = review["registration"]["sources"]
    assert "specialized-security-training-trends" in review["registration"]["requests"]
    evidence = {"url": "https://example.org/fixture", "kind": "specification",
                "observedAt": "2026-12-04T00:00:00Z", "confidence": "medium"}
    unknown = {"status": "unknown", "reason": "No implementation evidence"}
    project = {"id": "fixture", "name": "Fixture", "developments": [],
               "compatibility": {"classification": "unknown", "rationale": "No adapter test",
                                 "evidence": [], "confidence": "low"}}
    review["snapshot"]["projects"] = [
        {**project, "id": f"project-{i}", "repository": source} for i, source in enumerate(sources)]
    assessment = {
        "domains": ["mobile"], "benchmarks": ["mastg"], "stage": "unknown", "maturity": "emerging",
        "findings": [{"basis": "verified-observation", "claim": "Fixture guide", "evidence": [evidence]},
                     {"basis": "declared-roadmap", "claim": "Future guide", "evidence": [evidence]},
                     {"basis": "inference", "claim": "Possible overlap", "assumptions": "Stable APIs",
                      "confidence": "low", "evidence": [evidence]}],
        "momentum": {"direction": "unknown", "reason": "First observation"},
        "functionalQuality": "Unmeasured",
        "ai": {k: unknown for k in ("native", "plugin", "development", "infrastructure")},
        "forecasts": [],
        "competencies": [{"domain": "mobile", "status": "curriculum-only", "evidence": [evidence]}],
    }
    review["training"] = {
        "version": "1.0.0",
        "benchmarkGaps": {k: "Unverified fixture" for k in scope["benchmarks"] if k != "iot-essentials"},
        "offers": [{"benchmark": "iot-essentials", "issuer": "Fixture", "credential": "badge",
                    "name": "Example", "evidence": [evidence], "costs": [
                        {"component": "tuition", "amount": 1, "status": "quoted", "currency": "USD",
                         "delivery": "online", "region": "US", "tax": "unknown", "evidence": [evidence]}]}],
        "projects": {p["id"]: deepcopy(assessment) for p in review["snapshot"]["projects"]},
    }
    # Exercise every domain without implying any real project coverage.
    other = review["training"]["projects"]["project-1"]
    other["domains"] = [d for d in scope["criteria"] if d != "mobile"]
    other["competencies"] = [{"domain": d, "status": "gap", "evidence": [evidence]}
                             for d in other["domains"]]
    data["terminal_state"] = "terminal_success"
    check_portal(data, vet, evidence)
    vet(data, True, "#LandscapeRun")
    manual = {"request": "specialized-security-training-trends",
              "snapshot": review["snapshot"], "training": review["training"]}
    vet(manual, True, "#LandscapeReview")
    vet({**manual, "training": {}}, False, "#LandscapeReview")
    bad = deepcopy(data)
    del bad["results"][training_id]["training"]
    vet(bad, False, "#LandscapeRun")
    bad = deepcopy(data)
    bad["results"][training_id]["snapshot"]["projects"][0]["repository"] = evidence["url"]
    vet(bad, False, "#LandscapeRun")
    vet({**manual, "snapshot": bad["results"][training_id]["snapshot"]}, False, "#LandscapeReview")

    def check_training(change, valid=False):
        case = deepcopy(manual)
        t = case["training"]
        change(t, t["projects"]["project-0"])
        vet(case, valid, "#LandscapeReview")

    trend = {"direction": "rising", "metric": "fixture count", "previousValue": 1, "currentValue": 2,
             "previous": {**evidence, "observedAt": "2026-11-01T00:00:00Z"}, "current": evidence}
    lab = {"status": "demonstrated", "lab": scope["lab"], "authorizationBasis": "owned",
           "authorizationEvidence": evidence, "artifact": {**evidence, "kind": "benchmark"},
           "reproduction": "Offline fixture comparison", "result": "Matched expected output"}
    forecast = {"horizonMonths": 6, "claim": "Fixture extension", "confidence": 0.5,
                "basis": "inferred", "scenario": "baseline", "assumptions": "Stable API",
                "revisitAt": "2027-06-04T00:00:00Z", "evidence": [evidence]}
    ai = {"status": "deployed", "mechanism": "Fixture API", "execution": "local",
          "benefit": "Unmeasured", "cost": "Unknown", "privacy": "Offline",
          "license": "Unknown", "security": "Review required",
          "evidence": [{**evidence, "kind": "repository"}], "release": {**evidence, "kind": "release"}}
    sys.path.insert(0, str(ROOT / "oss-landscapes"))
    from presentation import material_projection
    fields = json.loads(run("cue", "export", "./oss-landscapes/contracts", "-e",
                            "materialComparison.fields"))
    baseline = material_projection(review, fields)
    for change, changed in (
        (lambda t, a: t["offers"][0]["costs"][0].update(amount=2), True),
        (lambda t, a: a["competencies"][0].update(status="gap"), True),
        (lambda t, a: a["ai"].update(native=ai), True),
        (lambda t, a: a.update(momentum=trend), True),
        (lambda t, a: a.update(forecasts=[{**forecast, "topic": "adoption", "direction": "steady"}]), True),
        (lambda t, a: a["findings"].reverse(), False),
        (lambda t, a: a["findings"][0].update(claim="Editorial revision"), False),
        (lambda t, a: t["benchmarkGaps"].update(sec617="Reworded"), False),
    ):
        case = deepcopy(review)
        training = case["training"]
        change(training, training["projects"]["project-0"])
        vet({**data, "results": {**data["results"], training_id: case}}, True, "#LandscapeRun")
        assert (material_projection(case, fields) != baseline) == changed
    case["training"]["projects"]["project-0"]["forecasts"] = [forecast]
    vet({**data, "results": {**data["results"], training_id: case}}, False, "#LandscapeRun")
    check_training(lambda t, a: a.update(forecasts=[forecast]), True)
    check_training(lambda t, a: a["ai"].update(native=ai), True)
    check_training(lambda t, a: a.update(momentum=trend), True)
    check_training(lambda t, a: a["competencies"][0].update(lab), True)
    for change in (
        lambda t, a: t["projects"].pop("project-0"),
        lambda t, a: t["projects"]["project-1"]["competencies"].pop(),
        lambda t, a: t["benchmarkGaps"].pop("sec617"),
        lambda t, a: t["benchmarkGaps"].update({"iot-essentials": "Duplicate"}),
        lambda t, a: t["offers"][0].update(credential="certification"),
        lambda t, a: t["offers"][0]["costs"][0].update(amount=-1),
        lambda t, a: t["offers"][0]["costs"][0].pop("currency"),
        lambda t, a: a["findings"][0].update(evidence=[]),
        lambda t, a: a["findings"][0].update(evidence=[{**evidence, "kind": "proposal"}]),
        lambda t, a: a["findings"][2].pop("assumptions"),
        lambda t, a: a.update(stage="production-ready"),
        lambda t, a: a.update(momentum={**trend, "previous": evidence}),
        lambda t, a: a.update(momentum={**trend, "direction": "declining"}),
        lambda t, a: a.update(forecasts=[{**forecast, "horizonMonths": 18}]),
        lambda t, a: a.update(forecasts=[{**forecast, "basis": "observed"}]),
        lambda t, a: a.update(forecasts=[{**forecast, "revisitAt": evidence["observedAt"]}]),
        lambda t, a: a["ai"].update(native={**ai, "evidence": [evidence]}),
        lambda t, a: a["ai"].update(native={"status": "deployed"}),
        lambda t, a: a["competencies"][0].update(domain="uav"),
        lambda t, a: a["competencies"][0].update(status="demonstrated"),
        lambda t, a: a["competencies"][0].update(lab, lab={**scope["lab"], "transmit": True}),
        lambda t, a: a["competencies"][0].update(lab, lab={**scope["lab"], "liveTargets": True}),
    ):
        check_training(change)

    receipt = {"request": entry["requests"][0], "snapshot": data["results"][key]["snapshot"]}
    vet(receipt, True, "#LandscapeReview")
    vet({**receipt, "training": review["training"]}, False, "#LandscapeReview")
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
                 *ROOT.glob("spaces/*.cue"), *ROOT.glob("security/*.cue"), ROOT / COVERAGE / "coverage.cue",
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
