"""Build a read-only Review Desk pack from a caller-authorized, pinned input."""

import json
import subprocess
from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from functools import cache

import ibis
import ivac_regulatory as regulatory
import ivac_regulatory_math as arithmetic
import ivac_workbench as wb
import pyarrow as pa


@dataclass(frozen=True)
class Scope:
    """Supplied independently by the caller, never read from a pack."""

    case_id: str
    snapshot_id: str
    source_version: str
    input_digest: str
    links: frozenset[str]


def fingerprint(value):
    return regulatory.digest(regulatory.exact_json(value).encode())


@cache
def _policy():
    return json.loads(
        subprocess.check_output(
            ["cue", "export", wb.PACKAGE, "-e", "deskPolicy"], cwd=regulatory.ROOT
        )
    )


def _join(review, anchors, digest):
    """Preserve link order and require one verified passage per edge."""
    edges = [
        {
            "workbenchID": review["workbench"]["id"],
            "snapshotID": review["snapshotID"],
            "sourceVersion": review["sourceVersion"],
            "linkID": link["id"],
            "anchorID": link["anchorID"],
            "position": i,
        }
        for i, link in enumerate(review["links"])
    ]
    if not edges:
        return []
    wb.cue_validate(edges, "[...#DeskEdgeRow]")
    basis = ["authorized-desk-projection"]

    def source(name):
        return {
            "id": name,
            "snapshotDigest": digest,
            "provenance": [digest],
            "admissibility": {
                "state": "admitted",
                "authority": "projection-only",
                "basis": basis,
            },
        }

    grain = {"keys": ["workbenchID", "snapshotID", "linkID"], "unit": "anchored-link"}
    ops = [
        {
            "kind": "join",
            "right": source("anchors"),
            "joinType": "inner",
            "on": [{"left": k, "right": k} for k in ("workbenchID", "anchorID")],
        },
        {"kind": "order", "by": [{"field": "position", "direction": "asc"}]},
    ]
    base = {"apiVersion": "factory.analytics-ir/v1", "id": "ivac-desk-edges"}
    plan = dict(
        **base,
        kind="RelationalPlan",
        steps=ops,
        outputGrain=grain,
        request=dict(
            **base,
            kind="AnalyticalRequest",
            source=source("edges"),
            grain=grain,
            operations=ops,
        ),
        provenance={
            "authority": "contracts/personal/ivac/workbench/desk.cue",
            "basis": basis,
        },
    )
    db = ibis.duckdb.connect()
    try:
        tables = {
            k: db.create_table(k, pa.Table.from_pylist(v))
            for k, v in [("edges", edges), ("anchors", anchors)]
        }
        rows = wb.execute_plan(plan, tables).expression.to_pyarrow().to_pylist()
        if [r["linkID"] for r in rows] != [e["linkID"] for e in edges]:
            raise ValueError("incomplete or ambiguous link projection")
        return rows
    finally:
        db.disconnect()


def _evaluate(unit, qualifications, links, policy):
    paths, candidates = [], []
    for cid, cls in sorted(unit["classes"].items()):
        for alt in cls["qualification"]["alternatives"]:
            q = qualifications.get((unit["id"], cid, alt["id"]))
            gaps = (
                list(q["coverageGaps"])
                if q
                else ["No professional assessment for this path."]
            )
            if q:
                if q["applicability"]["state"] != "selected":
                    gaps.append("Legal applicability unresolved.")
                if q["causation"]["state"] != "supported":
                    gaps.append(
                        "Causation has not been established by a qualified finding."
                    )
                if q["status"] != policy["candidateStatus"]:
                    gaps.append("Professional qualification incomplete.")
            if any(
                link["predicate"] == policy["veto"] and "target" not in link
                for link in links
            ):
                gaps.append("Unresolved unit-level contradiction.")
            results = []
            for criterion in alt["criteria"]:
                key = criterion["id"]
                target = {
                    "classID": cid,
                    "alternativeID": alt["id"],
                    "criterionID": key,
                }
                a = q["assessments"].get(key) if q else None
                evidence = {e["id"] for e in a["evidence"]} if a else set()
                matches = [link for link in links if link.get("target") == target]
                support = [
                    link["id"]
                    for link in matches
                    if link["predicate"] == policy["support"]
                    and link["evidenceID"] in evidence
                    and link["transcription"] == "image-checked"
                ]
                contrary = [
                    link["id"]
                    for link in matches
                    if link["predicate"] == policy["veto"]
                ]
                missing = list(a["missingEvidence"]) if a else ["Assessment missing."]
                state = a["disposition"] if a else "insufficient-evidence"
                if state == policy["requiredDisposition"] and not support:
                    missing.append("No checked passage for the assessed evidence.")
                if contrary:
                    gaps.append(f"{key} has contrary evidence.")
                if state != policy["requiredDisposition"] or missing:
                    gaps.append(f"{key} is unresolved or does not meet the criterion.")
                results.append(
                    dict(
                        **criterion,
                        disposition=state,
                        supporting=support,
                        contrary=contrary,
                        missing=missing,
                        context=[
                            link["id"]
                            for link in matches
                            if link["id"] not in support + contrary
                        ],
                        rationale=a["rationale"] if a else "",
                        findings=a["findings"] if a else [],
                    )
                )
            if not gaps and cid not in candidates:
                candidates.append(cid)
            paths.append(
                {
                    "classID": cid,
                    "label": cls["label"],
                    "citation": cls["citation"],
                    "percentage": cls["percentage"],
                    "alternativeID": alt["id"],
                    "applicability": q["applicability"] if q else None,
                    "evaluator": q["instance"]["evaluator"]["id"] if q else None,
                    "causation": q["causation"] if q else None,
                    "criteria": results,
                    "gaps": gaps,
                }
            )
    return {
        "paths": paths,
        "candidateClasses": candidates,
        "abstentionReason": None
        if candidates
        else "No fully supported, qualified alternative.",
        "adjudication": policy["adjudication"],
    }


def _calculation(compendium, as_of, selection, usage, links):
    """Only a separately supplied, synthetic selection can exercise arithmetic."""
    rule = _policy()["syntheticMoney"]
    trace = {"state": "unresolved", "adjudication": "not-determined", "steps": []}

    def stop(reason):
        return dict(trace, reason=reason)

    if usage != "synthetic-test" or compendium["source"]["contentKind"] != "synthetic":
        return stop("No admitted IVAC monetary rule.")
    if selection is None:
        return stop("No independent rate selection.")
    wb.cue_validate(selection, "#DeskCalculation")
    if (
        selection["version"] != rule["version"]
        or selection["asOf"] != as_of
        or selection["sourceVersion"] != compendium["source"]["id"]
    ):
        raise ValueError("calculation version mismatch")
    trace.update(
        rule=rule["version"], asOf=as_of, sourceVersion=selection["sourceVersion"]
    )
    seen, rates = set(), []
    with localcontext() as ctx:
        ctx.prec = max(
            80,
            len(regulatory.exact_json(selection))
            + len(regulatory.exact_json(compendium)),
        )
        for item in selection["selections"]:
            unit = item["unitID"]
            pct = compendium["units"][unit]["classes"][item["classID"]]["percentage"]
            step = dict(item, mapping=pct)
            trace["steps"].append(step)
            if item["overlap"] == "excluded":
                continue
            if (
                unit in seen
                or item["overlap"] != "clear"
                or any(
                    link["unitID"] == unit and link["predicate"] == "overlaps"
                    for link in links
                )
            ):
                return stop("Overlapping selections require review.")
            seen.add(unit)
            rate = item.get("selectedRate")
            if pct["kind"] == "fixed":
                if rate is not None and rate != pct["value"]:
                    raise ValueError("rate does not match selected class")
                rate = pct["value"]
            elif (
                pct["kind"] != "range"
                or rate is None
                or not pct["minimum"] <= rate <= pct["maximum"]
            ):
                return stop("A permitted rate must be selected.")
            delta = arithmetic.difference(rate, item.get("baseline"))
            if delta["state"] != "computed":
                return stop(delta["reason"])
            step.update(rate=rate, difference=delta["percentage"])
            rates.append(delta["percentage"])
        if not rates:
            return stop("No independent rates remain.")
        trace.update(
            arithmetic.aggregate(rates), aggregationRule=arithmetic.policy()["id"]
        )
        trace["state"] = "unresolved"
        if "monetaryBase" not in selection:
            return stop("Monetary basis missing.")
        base = selection["monetaryBase"]
        if isinstance(base, (float, bool)):
            raise TypeError("use exact decimal inputs")
        amount = Decimal(base) * trace["percentage"] / rule["divisor"]
        return dict(
            trace,
            state="synthetic-only",
            monetaryBase=base,
            rounding=rule["rounding"],
            amount=amount.quantize(
                Decimal(1).scaleb(-rule["places"]), rounding=ROUND_HALF_UP
            ),
        )


def project(review, *, scope, bindings, selection=None):
    """Validate a complete authorized snapshot before deriving any UI data."""
    review = deepcopy(review)
    w = review["workbench"]
    version, sid = review["sourceVersion"], review["snapshotID"]
    if (w["caseID"], sid, version, fingerprint(review)) != (
        scope.case_id,
        scope.snapshot_id,
        scope.source_version,
        scope.input_digest,
    ) or any(link["id"] not in scope.links for link in review["links"]):
        raise PermissionError("outside snapshot scope")
    wb.cue_validate(review, "#DeskReview")
    rows = wb.project(w, **bindings)
    corpus = w["corpusVersions"][version]
    compendium = corpus["compendium"]
    source = compendium["source"]
    if w["usage"] == "private-assessment" and source["contentKind"] != "official":
        raise ValueError("synthetic source in private assessment")
    if corpus["publicationKind"] != "enacted-regulation":
        raise ValueError("unverified schedule")
    for citation in [
        review["governingProvision"],
        *(i["citation"] for i in review["injuries"].values()),
    ]:
        vid = citation["sourceVersion"]
        v = w["corpusVersions"][vid]
        if v["publicationKind"] not in ("enacted-act", "enacted-regulation"):
            raise ValueError("unverified governing instrument")
        if (
            w["usage"] == "private-assessment"
            and v["source"]["contentKind"] != "official"
        ):
            raise ValueError("unofficial legal citation")
        interval = v["source"]["effective"]
        if review["asOf"] < interval["from"] or (
            interval["end"] == "bounded" and review["asOf"] >= interval["until"]
        ):
            raise ValueError("source version outside review date")
        text = regulatory.read_snapshot(v["source"], *bindings["corpus_paths"][vid])
        regulatory.verify_span(citation, text, vid)
    assessments = {}
    for q in w["qualifications"].values():
        key = (q["unitID"], q["classID"], q["alternativeID"])
        if q["compendium"] != compendium or key in assessments:
            raise ValueError("ambiguous assessment or compendium mismatch")
        for a in q["assessments"].values():
            for ref in a["evidence"]:
                eid = ref["id"]
                if (
                    eid not in w["evidence"]
                    or q["case"]["review"]["evidence"][eid] != w["evidence"][eid]
                ):
                    raise ValueError("assessment evidence differs from pinned record")
        assessments[key] = q

    grouped = defaultdict(list)
    sections = defaultdict(list)
    for link, row in zip(
        review["links"], _join(review, rows["anchor"], scope.input_digest), strict=True
    ):
        record = w["records"][link["recordID"]]
        anchor = w["anchors"][link["anchorID"]]
        if record["snapshotID"] != sid or link["anchorID"] not in record["anchorIDs"]:
            raise ValueError("link outside snapshot")
        producer = w["evidence"][row["evidenceID"]]["producer"]["id"]
        if link["predicate"] == "corroborates" and (
            record["kind"] != "clinical-evaluation"
            or w["actors"][producer]["kind"]
            not in ("medical-expert", "treating-clinician")
        ):
            raise ValueError("support requires a clinical record")
        grouped[link["schedule"], link["unitID"]].append(
            dict(link, evidenceID=row["evidenceID"], transcription=row["transcription"])
        )
        statements = [
            s
            for s in w["statements"].values()
            if s["recordID"] == record["id"] and link["anchorID"] in s["anchorIDs"]
        ]
        fields = [
            ("Relationship", link["predicate"]),
            ("Basis", link["basis"]),
            ("Producer", producer),
            ("Record type", record["kind"]),
            ("Record ID", record["id"]),
            ("Source", anchor),
            ("Statements", statements),
            (
                "Document dates",
                {
                    k: record[k]
                    for k in ("authored", "submitted", "received", "communicated")
                },
            ),
        ]
        if "duration" in link:
            fields.append(("Duration", link["duration"]))
        date = link["date"].get("value", "")
        sections[link["topic"].capitalize()].append(
            {
                "scope": {
                    "snapshotID": sid,
                    "sourceVersion": version,
                    "unitID": link["unitID"],
                    "schedule": link["schedule"],
                    "target": link.get("target"),
                },
                "id": link["id"],
                "title": row["exactText"].strip(),
                "description": link["date"].get("reason", ""),
                "date": date,
                "sort": date,
                "status": link["predicate"],
                "fields": fields,
                "links": [link["parentID"]] if "parentID" in link else [],
            }
        )

    units = []
    for uid, unit in compendium["units"].items():
        links = grouped["I", uid]
        evaluation = _evaluate(unit, assessments, links, _policy())
        units.append(
            dict(
                schedule="I",
                **{k: v for k, v in unit.items() if k != "classes"},
                links=[link["id"] for link in links],
                evaluation=evaluation,
            )
        )
    for uid, injury in review["injuries"].items():
        units.append(
            dict(
                schedule="II",
                **injury,
                links=[link["id"] for link in grouped["II", uid]],
            )
        )
    snapshot = w["snapshots"][sid]
    desk = {
        "inputDigest": scope.input_digest,
        "version": review["version"],
        "usage": w["usage"],
        "snapshot": snapshot,
        "sourceVersion": version,
        "instrument": source["instrument"],
        "asOf": review["asOf"],
        "effective": source["effective"],
        "governingProvision": review["governingProvision"],
        "review": compendium["review"]["state"],
        "coverage": compendium["coverageNote"],
        "gaps": w["coverageGaps"],
        "units": units,
        "calculation": _calculation(
            compendium, review["asOf"], selection, w["usage"], review["links"]
        ),
    }
    return {
        "format": "review-desk/1",
        "label": f"{sid} · {review['asOf']}",
        "asOf": review["asOf"],
        "sections": dict(sections),
        "desk": desk,
    }
