"""Verified Gazette source projection. No class selection or entitlement inference."""

import argparse
import json
import re
from pathlib import Path

import ivac_regulatory_schedule_index as schedule
import ivac_regulatory_sources as sources
from personal.ivac.regulatory.generated.annex_corpus import AnnexCorpus

TITLES = "I II III IV V VI VII VIII IX X XI XII".split()
FRACTION = re.compile(r",\d+")
TITLE_REFERENCE = r"Titres?\s+([IVX]+)(?:(?:\s*-\s*|\s+et\s+)([IVX]+))?\b"
PATTERNS = {
    "exception": r"\b(?:sauf|exception\w*|exclu\w*|nonobstant|à moins|toutefois|cependant|ne peut|ne doit|à l’exclusion)\b",
    "reference": rf"\b{TITLE_REFERENCE}|\b(?:voir|référer|renvoi|titres?|chapitre|annexe|articles?|unités?|rubrique|tableau)\b(?:\s+(?:[IVX]+|\d+(?:\.\d+)*)(?:\s*-\s*[IVX]+)?)?",
    "threshold": r"sous le seuil|seuil minimal",
}
EXTRA = {"percentage": r"\d+(?:,\d+)?\s*%", "alternative": r"\bou\b"}


def ratings(text, start, end, cite):
    lines = list(re.finditer(r"(?m)^.*$", text[start:end]))
    for i, line in enumerate(lines):
        s = line[0].strip()
        match = re.search(r"\s([1-6])$", s)
        if not match or "GAZETTE OFFICIELLE" in s:
            continue
        # In this pinned layout two rows wrap twice, the rest at most once.
        back = (
            2
            if s.startswith(("de 13 ou plus", "de la paroi inférieure"))
            else int(s[0].islower() or s.startswith("("))
        )
        yield {
            "citation": cite(start + lines[i - back].start(), start + line.end()),
            "score": int(match[1]),
        }


def project(index, candidate, text):
    source = index["acquisition"]
    blocks = []

    def add(key, annex, owners, a, b):
        def cite(x, y):
            return sources.citation(text, source["id"], x, y, key)

        marks = [
            dict(m) for m in candidate["markers"] if a <= m["citation"]["start"] < b
        ]
        for kind, pattern in (PATTERNS if annex == "I" else PATTERNS | EXTRA).items():
            for m in re.finditer(pattern, text[a:b], re.I):
                marks.append(
                    {"kind": kind, "citation": cite(a + m.start(), a + m.end())}
                )
        marks.sort(key=lambda m: m["citation"]["start"])
        for mark in marks:
            token = mark["citation"]["exactText"]
            if mark["kind"] == "percentage":
                mark["percentageText"] = token.rstrip("%").strip().replace(",", ".")
            if mark["kind"] == "severity":
                # The schedule scanner stops at the comma in GRAVITÉ 0,5.
                span = mark["citation"]
                fraction = FRACTION.match(text, span["end"], b)
                if fraction:
                    mark["citation"] = cite(span["start"], fraction.end())
                    mark["layoutAmbiguous"] = True
                    continue
                number = int(token.split()[-1])
                if number <= 8:
                    mark["severityNumber"] = number
                else:
                    # E.g. a running page number following GRAVITÉ.
                    mark["layoutAmbiguous"] = True
            if annex == "II" and mark["kind"] == "reference" and owners:
                targets = re.fullmatch(TITLE_REFERENCE, token, re.IGNORECASE)
                if targets:
                    mark["titleTargets"] = [v.upper() for v in targets.groups() if v]
        passages = []
        last = a
        for stop in [
            a + m.end() for m in re.finditer(r"\n[ \t]*\n(?:[ \t]*\n)*", text[a:b])
        ] + [b]:
            if stop == last or any(
                m["citation"]["start"] < stop < m["citation"]["end"] for m in marks
            ):
                continue
            passages.append(
                {
                    "citation": cite(last, stop),
                    "marks": [
                        m for m in marks if last <= m["citation"]["start"] < stop
                    ],
                }
            )
            last = stop
        blocks.append(
            {
                "id": key,
                "annex": annex,
                "owners": owners,
                "passages": passages,
                "ratings": (
                    list(ratings(text, a, b, cite)) if annex == "II" and owners else []
                ),
            }
        )

    contents = candidate["contents"]
    add("annex-I-contents", "I", [], contents["start"], contents["end"])
    for section in index["sections"]:
        for piece in section["pieces"]:
            owners = [
                u["number"] for u in index["units"] if piece["id"] in u["pieceIDs"]
            ]
            c = piece["citation"]
            add(piece["id"], "I", owners, c["start"], c["end"])
    start = candidate["annex"]["end"]
    end = re.compile(r"^ +ANNEXE III *$", re.M).search(text, start).start()
    headings = list(
        re.compile(r"^ {20,}Titre ([IVX]+) : (?!Surface *$)(.+)$", re.M).finditer(
            text, start, end
        )
    )
    if [m[1] for m in headings] != TITLES:
        raise ValueError("unexpected title sequence")
    add("annex-II-contents", "II", [], start, headings[0].start())
    groups = [i for i, m in enumerate(headings) if m[1] not in ("VII", "IX")]
    for i, j in zip(groups, groups[1:] + [len(headings)]):
        owners = TITLES[i:j]
        add(
            "title-" + "-".join(owners),
            "II",
            owners,
            headings[i].start(),
            headings[j].start() if j < len(headings) else end,
        )
    spans = [p["citation"] for b in blocks for p in b["passages"]]
    if (
        spans[0]["start"] != candidate["annex"]["start"]
        or spans[-1]["end"] != end
        or any(x["end"] != y["start"] for x, y in zip(spans, spans[1:]))
        or sum(len(b["ratings"]) for b in blocks) != 319
    ):
        raise ValueError("incomplete annex partition or rating inventory")
    return {
        "format": "ivac.annex-corpus/v1",
        "sourceVersion": source["id"],
        "textDigest": source["textDigest"],
        "semantics": "pending-review",
        "applicability": "unresolved",
        "units": index["units"],
        "blocks": blocks,
    }


def verified(record=None):
    index, candidate = [
        sources.read_json(sources.DATA / f"annex-i-2021.{part}.json")
        for part in ("schedule-index", "candidate")
    ]
    text = sources.verify_acquisition(candidate["acquisition"])
    schedule.verify(index, candidate, text)
    expected = project(index, candidate, text)
    if record is None:
        record = expected
    model = AnnexCorpus.model_validate_json(json.dumps(record))
    if (
        model.model_dump(mode="json", exclude_unset=True) != expected
        or record != expected
    ):
        raise ValueError("annex projection differs from pinned source")
    sources.spans.validate(record, "#PinnedAnnexCorpus")
    for c in sources.spans.citations(record):
        sources.spans.verify_span(c, text, record["sourceVersion"])
    return model, index["acquisition"]["url"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    model, url = verified()
    args.output.write_text(model.model_dump_json(exclude_unset=True), encoding="utf-8")
