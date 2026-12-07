"""Invented input for the local preview. No live records, ratings or legal rules."""

import json
import subprocess
import sys
from copy import deepcopy
from decimal import Decimal

import ivac_review_desk as desk
from ivac_regulatory import ROOT, digest


def example():
    home = ROOT / "personal/ivac/workbench"
    w = json.loads((home / "synthetic-workbench.json").read_text(), parse_float=Decimal)
    version = "synthetic-2021"
    comp = w["corpusVersions"][version]["compendium"]
    case = json.loads(
        subprocess.check_output(
            [
                "cue",
                "export",
                "./contracts/personal/ivac:ivac",
                "-e",
                "mockClinicalCase",
            ],
            cwd=ROOT,
        )
    )
    case["review"]["findings"]["syntheticCause"] = {
        "id": "syntheticCause",
        "kind": "causal-opinion",
        "axis": {"id": "primary"},
        "producer": {"id": "independentExpert"},
        "evidence": [{"id": "expertReport"}],
        "assertion": "Invented opinion for structural testing.",
    }
    w["subject"] = case["world"]["subject"]
    w["actors"].update(case["review"]["actors"])
    w["axes"].update(case["review"]["axes"])
    for s in w["statements"].values():
        s["subject"] = w["subject"]
    w["evidence"]["expertReport"] = case["review"]["evidence"]["expertReport"]
    w["records"]["expert"] = dict(
        w["records"]["clinical"],
        id="expert",
        evidence={"id": "expertReport"},
        anchorIDs=[],
    )
    note = home / "desk-example.txt"
    text = note.read_text()
    sha = digest(note.read_bytes())
    bindings = {
        "evidence_paths": {k: home / "synthetic.txt" for k in ("clinical", "internal")},
        "anchor_text_paths": {
            k: home / "synthetic.txt" for k in ("clinical", "internal")
        },
        "corpus_paths": {
            version: (ROOT / "personal/ivac/regulatory/fixtures/synthetic.txt",) * 2
        },
    }
    bindings["evidence_paths"]["expertReport"] = note
    lines = text.splitlines()
    for key, line in zip(("grip", "meal", "help", "counter"), lines):
        start = text.index(line)
        w["anchors"][key] = {
            "id": key,
            "evidence": {"id": "expertReport"},
            "page": 1,
            "artifactDigest": sha,
            "textDigest": sha,
            "start": start,
            "end": start + len(line),
            "exactText": line,
            "transcription": "image-checked",
        }
        bindings["anchor_text_paths"][key] = note
        w["records"]["expert"]["anchorIDs"].append(key)
    injury_source = deepcopy(comp["source"])
    injury_source.update(
        id="injury-example",
        snapshotDigest=sha,
        snapshotPath=str(note.relative_to(ROOT)),
    )
    injury_source["origin"].update(digest=sha, path=injury_source["snapshotPath"])
    w["corpusVersions"]["injury-example"] = {
        **w["corpusVersions"][version],
        "source": injury_source,
    }
    del w["corpusVersions"]["injury-example"]["compendium"]
    bindings["corpus_paths"]["injury-example"] = (note, note)
    citation = {
        "sourceVersion": "injury-example",
        "locator": "Example injury",
        "exactText": lines[-1],
        "start": text.index(lines[-1]),
        "end": len(text.rstrip()),
    }
    q = {
        "usage": "synthetic-test",
        "case": case,
        "compendium": comp,
        "instance": {
            "id": "example",
            "contract": {"id": "permanent-sequela", "version": "1.0.0"},
            "evaluator": {"id": "independentExpert"},
            "profile": {"id": "mock-profile"},
            "parameters": {},
        },
        "axis": {"id": "primary"},
        "unitID": "unitA",
        "classID": "classA",
        "alternativeID": "pathB",
        "applicability": {
            "state": "selected",
            "asOf": "2026-01-01",
            "selectedBy": {"id": "counsel"},
            "rationale": "Invented selection for testing only.",
        },
        "causation": {
            "state": "supported",
            "findings": [{"id": "syntheticCause"}],
            "rationale": "Invented professional opinion.",
        },
        "assessments": {
            "gamma": {
                "criterionID": "gamma",
                "disposition": "supported",
                "observations": [{"id": "functionalFailure"}],
                "findings": [{"id": "primaryFunctional"}],
                "evidence": [{"id": "expertReport"}],
                "missingEvidence": [],
                "rationale": "Invented assessment.",
            }
        },
        "status": "qualified-candidate",
        "adjudication": "not-determined",
        "coverageGaps": [],
    }
    w["qualifications"]["example"] = q
    target = {"classID": "classA", "alternativeID": "pathB", "criterionID": "gamma"}

    def link(key, topic, predicate, **extra):
        return dict(
            id=key,
            anchorID=key,
            recordID=key if key in w["records"] else "expert",
            topic=topic,
            predicate=predicate,
            basis="clinician-assessment",
            date={"state": "recorded", "value": "2025-12-11"},
            schedule="I",
            unitID="unitA",
            **extra,
        )

    links = [
        link("clinical", "assessment", "documents"),
        link("internal", "assessment", "documents"),
        link(
            "grip", "impairment", "corroborates", duration="unresolved", target=target
        ),
        link("meal", "activity", "impairs", parentID="grip", target=target),
        link("help", "support", "requires-support-for", parentID="meal", target=target),
        link(
            "counter",
            "timeline",
            "contradicts",
            target=dict(target, alternativeID="pathA", criterionID="beta"),
        ),
    ]
    links.append(
        dict(
            links[2],
            id="injury",
            topic="injury",
            schedule="II",
            unitID="hand",
            predicate="associated-with",
        )
    )
    del links[-1]["target"]
    value = {
        "version": "ivac.desk/v1",
        "workbench": w,
        "snapshotID": "initial",
        "sourceVersion": version,
        "asOf": "2026-01-01",
        "governingProvision": comp["units"]["unitA"]["evaluationRules"][0],
        "injuries": {
            "hand": {
                "id": "hand",
                "label": "Hand injury",
                "citation": citation,
                "rating": "B",
                "applicability": "unresolved",
                "rationale": "Illustrative entry only.",
            }
        },
        "links": links,
    }
    return value, bindings


def fixture_scope(value):
    return desk.Scope(
        "synthetic-case",
        "initial",
        "synthetic-2021",
        desk.fingerprint(value),
        frozenset(l["id"] for l in value["links"]),
    )


if __name__ == "__main__":
    value, bindings = example()
    try:
        pack = desk.project(value, scope=fixture_scope(value), bindings=bindings)
    except subprocess.CalledProcessError as e:
        print(e.stderr.decode()[:2200], file=sys.stderr)
        raise
    print(json.dumps(pack, default=str, ensure_ascii=False))
