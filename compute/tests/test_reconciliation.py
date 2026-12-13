"""Compare independently supplied capability observations against a pinned revision."""

import io
import json
import subprocess
import tarfile
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
POLICY = {"kind": "policy-citation", "revision": "fixture-v1", "ref": "fixture/policy.cue#rule"}
RECEIPT = {
    "kind": "behavior-receipt", "ref": "fixture:independent-observation",
    "observer": "fixture-probe", "observedAt": "2026-01-01T00:00:00Z",
}


def export(expression):
    return json.loads(subprocess.check_output(
        ["cue", "export", "./compute", "-e", expression], cwd=ROOT, text=True,
    ))


def vet(record, package="./contracts/state", schema="#CapabilityComparison"):
    return subprocess.run(
        ["cue", "vet", "-c", package, "-d", schema, "json:", "-"],
        input=json.dumps(record), cwd=ROOT, capture_output=True, text=True,
    )


@pytest.fixture
def comparison():
    return {
        "capability": "example",
        "scope": "observed-behavior",
        "owner": "compute",
        "baselineRevision": "fixture-v1",
        "desired": {"supervisor": "systemd", "workers": ["observer"]},
        "disposition": "agreement",
        "evidence": [RECEIPT],
    }


@pytest.mark.parametrize("observed,disposition,valid", [
    ({"workers": ["observer"], "supervisor": "systemd"}, "agreement", True),
    ({"workers": ["observer"], "supervisor": "systemd"}, "confirmed-drift", False),
    ({"workers": ["observer"], "supervisor": "s6"}, "confirmed-drift", True),
    ({"supervisor": "systemd"}, "agreement", False),
    ({"supervisor": "systemd"}, "missing-evidence", False),
    ({"supervisor": "systemd"}, "inapplicable", False),
])
def test_independent_observation(comparison, observed, disposition, valid):
    comparison.update(observed=observed, disposition=disposition)
    if disposition in {"inapplicable", "missing-evidence"}:
        comparison["reason"] = "synthetic scope"
    if disposition == "inapplicable":
        comparison["applicabilityRule"] = POLICY["ref"]
        comparison["evidence"] = [POLICY]
    result = vet(comparison)
    assert (result.returncode == 0) == valid, result.stderr


@pytest.mark.parametrize("disposition", ["agreement", "confirmed-drift"])
def test_comparable_cases_require_supplied_observation_and_evidence(comparison, disposition):
    comparison["disposition"] = disposition
    assert vet(comparison).returncode != 0
    comparison["observed"] = comparison["desired"] if disposition == "agreement" else 0
    comparison["evidence"] = []
    assert vet(comparison).returncode != 0


@pytest.mark.parametrize("disposition", ["missing-evidence", "inapplicable"])
def test_unknown_or_inapplicable_requires_a_reason(comparison, disposition):
    comparison.update(disposition=disposition, evidence=[])
    if disposition == "inapplicable":
        comparison.update(applicabilityRule=POLICY["ref"], evidence=[POLICY])
    assert vet(comparison).returncode != 0
    comparison["reason"] = "No applicable fixture probe."
    result = vet(comparison)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("scope", [None, "planned-effect"])
def test_scope_must_identify_policy_or_behavior(comparison, scope):
    comparison["observed"] = comparison["desired"]
    if scope is None:
        del comparison["scope"]
    else:
        comparison["scope"] = scope
    result = vet(comparison)
    assert result.returncode != 0 and "scope" in result.stderr


@pytest.mark.parametrize("rule,evidence", [
    (None, [POLICY]), (POLICY["ref"], []), ("fixture:unrelated", [POLICY]),
    (POLICY["ref"], [{**RECEIPT, "ref": POLICY["ref"]}]),
])
def test_exclusion_requires_the_rule_in_its_policy_evidence(comparison, rule, evidence):
    comparison.update(disposition="inapplicable", reason="Endpoint-only host", evidence=evidence)
    if rule is not None:
        comparison["applicabilityRule"] = rule
    assert vet(comparison).returncode != 0


@pytest.mark.parametrize("scope,evidence,valid", [
    ("observed-behavior", [POLICY], False),
    ("observed-behavior", [RECEIPT], True),
    ("observed-behavior", [POLICY, RECEIPT], True),
    ("integrated-policy", [RECEIPT], False),
    ("integrated-policy", [POLICY], True),
    ("integrated-policy", [RECEIPT, POLICY], True),
    ("integrated-policy", [{**POLICY, "revision": "unrelated-baseline"}], False),
    ("observed-behavior", [RECEIPT["ref"]], False),
    ("observed-behavior", [{"kind": "behavior-receipt", "ref": POLICY["ref"]}], False),
])
@pytest.mark.parametrize("disposition", ["agreement", "confirmed-drift"])
def test_result_requires_scope_appropriate_evidence(comparison, scope, evidence, valid, disposition):
    comparison.update(scope=scope, disposition=disposition, evidence=evidence,
                      observed=comparison["desired"] if disposition == "agreement" else "other")
    result = vet(comparison)
    assert (result.returncode == 0) == valid, result.stderr


def test_policy_gap_cannot_promote_compute_runtime():
    row = export('reconciliation.rows["codex-app-server"]')
    row.pop("reason")
    for disposition, observed in [("agreement", row["desired"]), ("confirmed-drift", "unmanaged")]:
        promoted = {**row, "disposition": disposition, "observed": observed}
        assert vet(promoted, "./compute", "#ComputeComparison").returncode != 0
        promoted["evidence"] = [*row["evidence"], RECEIPT]
        result = vet(promoted, "./compute", "#ComputeComparison")
        assert result.returncode == 0, result.stderr


def test_matrix_separates_pinned_policy_drift_from_observation_gaps(tmp_path):
    matrix = export("reconciliation")
    rows = matrix["rows"]
    expected = {
        "confirmed-drift": {"worker-supervision", "python-execution"},
        "agreement": {"service-management", "python-packaging", "xonsh",
                      "runtime-activation", "domain-execution"},
        "missing-evidence": {"codex-app-server", "desktop-worktrees", "android-access"},
    }
    assert set(rows) == set.union(*expected.values())
    for disposition, keys in expected.items():
        assert {key for key, row in rows.items() if row["disposition"] == disposition} == keys
    for key, row in rows.items():
        assert row["capability"] == key
        assert row["scope"] == (
            "observed-behavior" if key in expected["missing-evidence"] else "integrated-policy"
        )
        assert row["baselineRevision"] == matrix["baselineRevision"]

    # Evaluate the cited CUE at the compared revision. Live admission and
    # supervision may subsequently change without invalidating this inventory.
    revision = matrix["baselineRevision"]
    archive = subprocess.check_output([
        "git", "archive", "--format=tar", revision, "--", "cue.mod/module.cue",
        ":(glob)contracts/*.cue", ":(glob)contracts/state/*.cue", ":(glob)operations/*.cue",
        ":(glob)compute/*.cue", "ivac/worktree.cue",
    ], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as sources:
        sources.extractall(tmp_path, filter="data")

    def pinned_export(package, expression):
        return json.loads(subprocess.check_output(
            ["cue", "export", package, "-e", expression], cwd=tmp_path,
        ))

    for row in rows.values():
        for evidence in row["evidence"]:
            assert evidence["kind"] == "policy-citation" and evidence["revision"] == revision
            path, selector = evidence["ref"].split("#")
            assert (tmp_path / path).is_file()
            package = "./compute" if path.startswith("compute/") else path
            pinned_export(package, selector)
    policy = pinned_export("./compute", "harnessReview.architecture.capabilities")
    assert policy["s6"]["decision"] == "conditional"
    assert policy["uv"]["decision"] == "adopt" and "uvRun" not in policy
    assert pinned_export("./compute", "admission.disposition") == "proposed"
    assert pinned_export("./compute", "domain.domainWork") == rows["domain-execution"]["observed"]


def test_reference_supervision_and_qualified_python_execution():
    policy = export("harnessReview.architecture.capabilities")
    assert policy["s6"]["decision"] == "reject"
    assert policy["uv"]["decision"] == "adopt"
    assert policy["uvRun"]["decision"] == "conditional"


def test_domain_rejects_observation_from_another_capability():
    row = export('reconciliation.rows["worker-supervision"]')
    row["observed"] = "uv-offline-release"
    result = vet(row, "./compute", "#ComputeComparison")
    assert result.returncode != 0 and "observed" in result.stderr
