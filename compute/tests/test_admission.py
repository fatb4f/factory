"""Qualify the admission decision against CUE and the pinned public Git tree."""

import json
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def export(expression):
    return json.loads(output("cue", "export", "./compute", "-e", expression))


@pytest.fixture
def decision():
    return export("admission")


def vet(record, tmp_path):
    fixture = tmp_path / "decision.json"
    fixture.write_text(json.dumps(record), encoding="utf-8")
    return subprocess.run(
        ["cue", "vet", "-c", "./compute", str(fixture), "-d", "#AdmissionDecision"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )


def verify_sources(record):
    revision = record["baseline"]
    assert output("git", "cat-file", "-t", revision) == "commit"
    for source in record["sources"].values():
        path = source["path"]
        entry = output("git", "ls-tree", revision, "--", path)
        assert entry, f"missing baseline path {path}"
        mode, kind, blob_path = entry.split(" ", 2)
        blob, actual_path = blob_path.split("\t")
        assert kind == "blob" and mode in {"100644", "100755"}
        assert actual_path == path and blob == source["blob"], f"mismatched source {path}"

    # The absence finding covers only this tree and the two root workspace paths.
    assert output("git", "ls-tree", "-r", "--name-only", revision, "--", "compute",
                  "pyproject.toml", "uv.lock").splitlines() == [
        "compute/AGENTS.md", "compute/contract.cue",
    ]


def test_xonsh_is_deferred_for_initial_operator_access():
    capabilities = export("harnessReview.architecture.capabilities")
    assert capabilities["xonsh"]["decision"] == "defer"
    assert capabilities["uv"]["decision"] == "adopt"


def test_concrete_candidate(decision, tmp_path):
    result = vet(decision, tmp_path)
    assert result.returncode == 0, result.stderr
    assert decision["activeAuthority"] == export("domain")
    verify_sources(decision)


@pytest.mark.parametrize("disposition", [
    "proposed", "accepted", "scope-accepted-authority-pending", "deferred", "rejected",
])
def test_consistent_disposition(decision, disposition, tmp_path):
    decision.update(disposition=disposition, activeAuthority=export(
        "candidateAuthority" if disposition == "accepted" else "qualification"
    ))
    result = vet(decision, tmp_path)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("disposition,binding", [
    ("accepted", None), ("accepted", "qualification"), ("proposed", "candidateAuthority"),
    ("scope-accepted-authority-pending", "candidateAuthority"),
    ("deferred", "candidateAuthority"), ("rejected", "candidateAuthority"),
])
def test_invalid_binding(decision, disposition, binding, tmp_path):
    decision["disposition"] = disposition
    if binding:
        decision["activeAuthority"] = export(binding)
    else:
        del decision["activeAuthority"]
    result = vet(decision, tmp_path)
    assert result.returncode != 0 and "activeAuthority" in result.stderr, result.stderr


@pytest.mark.parametrize("path,value", [
    (("baseline",), "1682dfdc"),
    (("sources", "compute"), None),
    (("sources", "compute", "path"), "operations/contract.cue"),
    (("findings", "implementation"), "implemented"),
    (("findings", "runtime"), "qualified"),
    (("findings", "clientConsumption"), "verified"),
])
def test_invalid_evidence(decision, path, value, tmp_path):
    parent = decision
    for key in path[:-1]:
        parent = parent[key]
    if value is None:
        del parent[path[-1]]
    else:
        parent[path[-1]] = value
    result = vet(decision, tmp_path)
    assert result.returncode != 0 and path[-1] in result.stderr, result.stderr


def test_mismatched_git_object(decision):
    source = decision["sources"]["compute"]
    source["blob"] = decision["sources"]["operations"]["blob"]
    with pytest.raises(AssertionError, match="mismatched source compute/contract.cue"):
        verify_sources(decision)


@pytest.mark.parametrize("field", ["status", "currentBoundary"])
def test_review_rejects_parallel_admission_claims(field):
    # Old review annotations must not create a second admission disposition.
    result = subprocess.run(
        ["cue", "export", "./compute", "-e", f'harnessReview & {{{field}: "accepted"}}'],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0, result.stdout
    assert f"{field}: only architecture belongs in harnessReview" in result.stderr, result.stderr


def test_effective_scope_is_offline_only(decision, tmp_path):
    assert decision["disposition"] == "accepted"
    assert decision["activeAuthority"] == export("candidateAuthority")
    assert decision["activeAuthority"]["domainWork"] == "offline-contracts-and-instruction-projection"
    assert export("qualification.domainWork") == "not-admitted"
    decision["activeAuthority"]["domainWork"] = "runtime-activation"
    result = vet(decision, tmp_path)
    assert result.returncode != 0 and "domainWork" in result.stderr, result.stderr
