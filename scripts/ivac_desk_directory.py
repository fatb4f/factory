"""Reference-only navigation in the initial Gazette. No case data or selections."""

import json
import re

import ivac_legal_units as legal
import ivac_regulatory_sources as sources
import ivac_workbench as wb


def directory():
    index = sources.read_json(sources.DATA / "annex-i-2021.schedule-index.json")
    schedule = legal.Schedule(
        index, sources.read_json(sources.DATA / "annex-i-2021.candidate.json")
    )
    text = sources.verify_acquisition(index["acquisition"])
    start, end = [
        re.search(rf"^ +ANNEXE {n} *$", text, re.MULTILINE).start()
        for n in ("II", "III")
    ]
    # Match each full contents title exactly once in the body. Short cross-
    # references (especially "Titre XI : Surface") are not title boundaries.
    labels = re.findall(
        r"^ +(?:Titre [IVX]+ *: *[^\n]+)", text[start:end], re.MULTILINE
    )[:12]
    positions = []
    for label in labels:
        matches = list(
            re.finditer(
                r"^ +" + re.escape(label.strip()) + r"(?: \*)? *$",
                text[start:end],
                re.MULTILINE,
            )
        )
        if len(matches) != 2:
            raise ValueError("ambiguous Schedule II title")
        positions.append(start + matches[1].start())
    if positions != sorted(set(positions)):
        raise ValueError("unexpected title order")
    titles = [
        sources.citation(text, schedule.version, left, right, name.strip())
        for name, left, right in zip(
            labels, positions, positions[1:] + [end], strict=True
        )
    ]
    wb.cue_validate(
        {
            "sourceVersion": schedule.version,
            "applicability": "unresolved",
            "titles": titles,
        },
        "#DeskDirectory",
    )
    sections = {"Provisions": []}
    units = []
    for leaf in index["units"]:
        unit = schedule.unit(leaf["number"])
        label = leaf["label"]["exactText"].strip()
        units.append(
            {
                "schedule": "I",
                "id": leaf["number"],
                "label": label,
                "citation": leaf["label"],
                "evaluationRules": [piece["citation"] for piece in unit.source_pieces],
                "links": [],
                "referenceOnly": True,
            }
        )
    for i, citation in enumerate(titles, 1):
        units.append(
            {
                "schedule": "II",
                "id": str(i),
                "label": citation["locator"],
                "citation": citation,
                "links": [],
                "referenceOnly": True,
            }
        )
    for u in units:
        sections["Provisions"].append(
            {
                "id": u["schedule"] + "/" + u["id"],
                "title": u["label"],
                "status": "unresolved",
                "fields": [
                    ("Source", u["citation"]),
                    ("Provisions", u.get("evaluationRules", [])),
                ],
            }
        )
    date = index["acquisition"]["publicationDate"]
    desk = {
        "version": "ivac.desk/v1",
        "usage": "reference-only",
        "snapshot": {"id": schedule.version, "published": date},
        "sourceVersion": schedule.version,
        "instrument": "Gazette officielle du Québec",
        "asOf": date,
        "effective": {"end": "unknown"},
        "governingProvision": index["globalRules"][0],
        "review": "pending review",
        "coverage": "Initial publication only. Applicability and subsequent amendments require review.",
        "gaps": [],
        "units": units,
        "calculation": {
            "state": "unresolved",
            "adjudication": "not-determined",
            "reason": "Reference text only. No case or applicable calculation rule selected.",
        },
    }
    return {
        "format": "review-desk/1",
        "label": "Gazette · 2021",
        "asOf": date,
        "sections": sections,
        "desk": desk,
    }


if __name__ == "__main__":
    print(json.dumps(directory(), ensure_ascii=False))
