"""Enrich an external review-desk/1 export without mutating the evidence profile."""

import argparse
import json
import os
from pathlib import Path

from ivac_annex_corpus import verified
from ivac_review_profile import validate_profile, _unique_object

SOURCE = "Annex sources"
SCORES = "Annexe II ratings"


def enrich(snapshot, model, url):
    sections = snapshot["sections"]
    if (
        snapshot["format"] != "review-desk/1"
        or "annexCorpus" in snapshot
        or {SOURCE, SCORES} & sections.keys()
    ):
        raise ValueError("expected a fresh review-desk/1 snapshot")
    corpus = model.model_dump(mode="json", exclude_unset=True)
    units = sections["Sequela units"]
    if sorted(x["id"] for x in units) != sorted(
        "Sequela units/" + u["number"] for u in corpus["units"]
    ):
        raise ValueError("missing, duplicate or unknown unit")
    by_id = {x["id"]: x for x in units}
    sections[SOURCE], sections[SCORES] = [], []
    snapshot["annexCorpus"] = corpus
    titles = {
        t: SOURCE + "/" + b["id"]
        for b in corpus["blocks"]
        if b["annex"] == "II"
        for t in b["owners"]
    }
    for block in corpus["blocks"]:
        key = SOURCE + "/" + block["id"]
        owners = block["owners"]
        links = ["Sequela units/" + n for n in owners] if block["annex"] == "I" else []
        for owner in links:
            by_id[owner]["links"].append(key)
        common = dict(
            status="Source candidate · applicability unresolved",
            date="2021-09-29",
            document=None,
            urls=[["Gazette officielle du Québec", url]],
        )
        fields = []
        for passage in block["passages"]:
            c = passage["citation"]
            for mark in passage["marks"]:
                for target in mark.get("titleTargets", []):
                    if titles[target] != key and titles[target] not in links:
                        links.append(titles[target])
            fields.append([f'{c["start"]}–{c["end"]}', c["exactText"]])
        for rating in block["ratings"]:
            c = rating["citation"]
            rid = SCORES + "/" + str(c["start"])
            links.append(rid)
            label = " ".join(c["exactText"].split()[:-1])
            sections[SCORES].append(
                dict(
                    common,
                    id=rid,
                    title=label,
                    description=c["exactText"].strip(),
                    fields=[
                        ["Titre", ", ".join(owners)],
                        ["Cote de gravité", str(rating["score"])],
                        ["Source", f'{c["sourceVersion"]} [{c["start"]}, {c["end"]})'],
                    ],
                    links=[key],
                )
            )
        sections[SOURCE].append(
            dict(
                common,
                id=key,
                title="Annexe " + block["annex"] + " · " + block["id"],
                description="Gazette 2021-39 · "
                + (", ".join(owners) or "Table des matières"),
                fields=fields,
                links=links,
            )
        )
    return snapshot


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists() or any((parent / ".git").exists() for parent in out.parents):
        raise ValueError("choose a new private output outside Git")
    data = json.loads(
        args.snapshot.read_text(encoding="utf8"), object_pairs_hook=_unique_object
    )
    validate_profile(data["evidenceProfile"])
    result = enrich(data, *verified())
    with os.fdopen(
        os.open(out, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf8"
    ) as f:
        json.dump(result, f, ensure_ascii=False, allow_nan=False)
