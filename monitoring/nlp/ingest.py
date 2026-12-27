"""Stage 1: Contract-driven raw ingestion with provenance normalization and hashing."""

from __future__ import annotations

import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

from .config import ROOT, index_sources

WORLD_TARGET_SPECS = (
    ("industrial-signals", "world-industrial-signals-manifest", "world.industrial-signals", "engineering-industrial"),
    ("industrial-constraints", "world-industrial-constraints-manifest", "world.industrial-constraints", "engineering-industrial"),
    ("engineering-signals", "world-engineering-signals-manifest", "world.engineering-signals", "engineering-industrial"),
    ("canada-clean-energy", "world-canada-clean-energy-manifest", "world.canada-clean-energy", "government-policy"),
    ("canada-climate-readiness", "world-canada-climate-readiness-manifest", "world.canada-climate-readiness", "government-policy"),
)


def canonical_text(title: str, body: str) -> str:
    """Return the canonical text representation indexed by verbatim evidence spans."""
    return f"{title.strip()}\n\n{body.strip()}"


def raw_text_hash(title: str, body: str) -> str:
    """Deterministic SHA-256 digest of the normalized raw text."""
    return sha256(canonical_text(title, body).encode("utf-8")).hexdigest()


def slugify(value: str, max_len: int = 64) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not slug:
        slug = "item"
    return slug[:max_len].strip("-") or "item"


def normalize_raw_item(
    raw: dict[str, Any],
    source_spec: dict[str, Any],
    captured_at: str,
) -> dict[str, Any]:
    """Normalize a single raw item against its declared CUE source specification."""
    title = str(raw["title"]).strip()
    body = str(raw["body"]).strip()
    if not title or not body:
        raise ValueError(f"raw item {raw.get('rawID', '<unnamed>')} must have non-empty title and body")

    item: dict[str, Any] = {
        "rawID": slugify(str(raw["rawID"]), max_len=96),
        "sourceID": source_spec["id"],
        "sourceDomainID": str(raw.get("sourceDomainID") or source_spec["sourceDomain"]),
        "sourceCategory": str(raw.get("sourceCategory") or source_spec["category"]),
        "publisher": str(raw.get("publisher") or source_spec["publisher"]).strip(),
        "channel": str(raw.get("channel") or source_spec["channel"]).strip(),
        "sourceURL": str(raw["sourceURL"]).strip(),
        "capturedAt": str(raw.get("capturedAt") or captured_at),
        "title": title,
        "body": body,
        "language": str(raw.get("language") or "en"),
        "rawSHA256": raw_text_hash(title, body),
        "admissionRole": str(raw.get("admissionRole") or source_spec["admissionRole"]),
    }
    if raw.get("publishedAt"):
        item["publishedAt"] = str(raw["publishedAt"]).strip()
    if raw.get("metadata"):
        item["metadata"] = {
            str(k): v
            for k, v in raw["metadata"].items()
            if isinstance(v, (str, int, float, bool))
        }
    return item


def ingest_fixture_bundle(
    fixture_path: Path,
    manifest: dict[str, Any],
    *,
    run_id: str | None = None,
    captured_at: str | None = None,
) -> dict[str, Any]:
    """Ingest a deterministic local fixture bundle governed by sources.cue."""
    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    sources = index_sources(manifest)
    resolved_run_id = run_id or str(payload["runID"])
    resolved_captured_at = captured_at or str(payload["capturedAt"])

    items: list[dict[str, Any]] = []
    counts_by_source: dict[str, int] = {}

    for raw in payload.get("items", []):
        source_id = raw["sourceID"]
        if source_id not in sources:
            raise ValueError(f"undeclared sourceID in fixture: {source_id}")
        spec = sources[source_id]
        normalized = normalize_raw_item(raw, spec, resolved_captured_at)
        items.append(normalized)
        counts_by_source[source_id] = counts_by_source.get(source_id, 0) + 1

    attempts: list[dict[str, Any]] = []
    coverage_gaps: list[dict[str, Any]] = []
    seen_attempt_sources: set[str] = set()

    for source_id, count in sorted(counts_by_source.items()):
        spec = sources[source_id]
        attempts.append({
            "sourceID": source_id,
            "channel": spec["channel"],
            "connector": spec["connector"],
            "attemptedAt": resolved_captured_at,
            "outcome": "acquired",
            "itemCount": count,
        })
        seen_attempt_sources.add(source_id)

    for status in payload.get("sourceStatuses", []):
        source_id = status["sourceID"]
        if source_id not in sources:
            raise ValueError(f"undeclared sourceID in sourceStatuses: {source_id}")
        if source_id in seen_attempt_sources:
            continue
        spec = sources[source_id]
        outcome = str(status["outcome"])
        attempt: dict[str, Any] = {
            "sourceID": source_id,
            "channel": spec["channel"],
            "connector": spec["connector"],
            "attemptedAt": str(status.get("attemptedAt") or resolved_captured_at),
            "outcome": outcome,
            "itemCount": 0,
        }
        if outcome not in ("acquired", "empty"):
            detail = str(status.get("errorDetail") or "Source unavailable during bounded run")
            attempt["errorDetail"] = detail
            coverage_gaps.append({
                "gapID": slugify(status.get("gapID") or f"gap-{source_id}-{outcome}"),
                "sourceID": source_id,
                "sourceDomainID": spec["sourceDomain"],
                "leafID": spec["targetLeaves"][0],
                "gapKind": str(status.get("gapKind") or "source-unavailable"),
                "severity": str(status.get("severity") or "material"),
                "description": str(status.get("gapDescription") or detail),
                "affectsSignalIDs": [],
            })
        attempts.append(attempt)
        seen_attempt_sources.add(source_id)

    for extra_gap in payload.get("coverageGaps", []):
        gap_entry: dict[str, Any] = {
            "gapID": slugify(str(extra_gap["gapID"])),
            "sourceDomainID": str(extra_gap["sourceDomainID"]),
            "leafID": str(extra_gap["leafID"]),
            "gapKind": str(extra_gap["gapKind"]),
            "severity": str(extra_gap.get("severity") or "informational"),
            "description": str(extra_gap["description"]),
            "affectsSignalIDs": [],
        }
        if extra_gap.get("sourceID"):
            gap_entry["sourceID"] = str(extra_gap["sourceID"])
        coverage_gaps.append(gap_entry)

    items.sort(key=lambda item: item["rawID"])
    attempts.sort(key=lambda att: att["sourceID"])
    coverage_gaps.sort(key=lambda gap: gap["gapID"])

    return {
        "schemaVersion": "factory.nlp-ingestion/v1",
        "runID": resolved_run_id,
        "capturedAt": resolved_captured_at,
        "attempts": attempts,
        "items": items,
        "coverageGaps": coverage_gaps,
    }


def ingest_world_manifests(
    world_run_id: str,
    manifest: dict[str, Any],
    *,
    root: Path = ROOT,
    captured_at: str | None = None,
) -> dict[str, Any]:
    """Ingest real committed Factory world manifests for all active Wave-1 leaves."""
    sources = index_sources(manifest)
    items: list[dict[str, Any]] = []
    attempts: list[dict[str, Any]] = []
    coverage_gaps: list[dict[str, Any]] = []
    resolved_captured_at = captured_at

    for leaf_id, source_id, domain_id, category in WORLD_TARGET_SPECS:
        spec = sources[source_id]
        run_dir = root / "world" / leaf_id / "runs" / world_run_id
        manifest_path = run_dir / "manifest.json"
        if not manifest_path.is_file():
            gap_ts = resolved_captured_at or "2026-11-27T15:38:05Z"
            attempts.append({
                "sourceID": source_id,
                "channel": spec["channel"],
                "connector": "world-manifest",
                "attemptedAt": gap_ts,
                "outcome": "unavailable",
                "itemCount": 0,
                "errorDetail": f"No committed manifest found at world/{leaf_id}/runs/{world_run_id}/manifest.json",
            })
            coverage_gaps.append({
                "gapID": f"gap-{leaf_id}-manifest-missing",
                "sourceID": source_id,
                "sourceDomainID": domain_id,
                "leafID": leaf_id,
                "gapKind": "source-unavailable",
                "severity": "material",
                "description": f"Retained run manifest missing for {leaf_id} run {world_run_id}.",
                "affectsSignalIDs": [],
            })
            continue

        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        gen_at = str(data["generatedAt"])
        if resolved_captured_at is None:
            resolved_captured_at = gen_at

        leaf_items: list[dict[str, Any]] = []
        if leaf_id == "industrial-constraints":
            evidence_path = run_dir / data["artifacts"]["evidence"]
            records = json.loads(evidence_path.read_text(encoding="utf-8"))
            docs = {rec["id"]: rec for rec in records if rec.get("kind") == "document"}
            for rec in records:
                if rec.get("kind") != "event-observation":
                    continue
                prov = rec["provenance"]
                primary_doc = next(
                    (docs[ref["id"]] for ref in rec.get("evidence", []) if ref["id"] in docs),
                    None,
                )
                url = (primary_doc or {}).get("uri") or prov["recordID"]
                body_parts = [rec["headline"]]
                actors = ", ".join(a["label"] for a in rec.get("actors", []))
                if actors:
                    body_parts.append(f"Observed actors: {actors}.")
                surfaces = ", ".join(rec.get("relevance", {}).get("industrialSurfaces", []))
                if surfaces:
                    body_parts.append(f"Industrial surfaces: {surfaces}.")
                leaf_items.append(normalize_raw_item({
                    "rawID": f"{leaf_id}-{rec['id']}",
                    "sourceDomainID": domain_id,
                    "sourceCategory": category,
                    "publisher": prov.get("publisher") or spec["publisher"],
                    "channel": prov.get("channel") or spec["channel"],
                    "sourceURL": url,
                    "publishedAt": prov.get("observedAt") or rec.get("announcedAt"),
                    "capturedAt": prov.get("acquiredAt") or gen_at,
                    "title": rec["headline"],
                    "body": " ".join(body_parts),
                    "language": "en",
                    "admissionRole": "primary-record",
                    "metadata": {"worldLeaf": leaf_id, "nativeEventID": rec["id"]},
                }, spec, gen_at))
            for gap in data.get("publication", {}).get("coverageGaps", []):
                coverage_gaps.append({
                    "gapID": slugify(f"{leaf_id}-{gap['id']}"),
                    "sourceID": source_id,
                    "sourceDomainID": domain_id,
                    "leafID": leaf_id,
                    "gapKind": "bounded-scope",
                    "severity": "informational",
                    "description": str(gap["description"]),
                    "affectsSignalIDs": [],
                })
        else:
            for event in data.get("events", []):
                prov = event["provenance"]
                body_parts = [event["headline"]]
                if event.get("mechanism"):
                    body_parts.append(f"Engineering mechanism: {event['mechanism']}")
                if event.get("claimedChange"):
                    body_parts.append(f"Claimed performance change: {event['claimedChange']}")
                detail = event.get("detail")
                if isinstance(detail, dict):
                    if detail.get("program"):
                        body_parts.append(f"Program: {detail['program']}.")
                    if detail.get("instrument"):
                        body_parts.append(f"Funding instrument: {detail['instrument']}.")
                leaf_items.append(normalize_raw_item({
                    "rawID": f"{leaf_id}-{event['id']}",
                    "sourceDomainID": domain_id,
                    "sourceCategory": category,
                    "publisher": prov.get("publisher") or prov.get("source") or spec["publisher"],
                    "channel": prov.get("channel") or spec["channel"],
                    "sourceURL": prov["recordID"],
                    "publishedAt": prov.get("publishedAt") or prov.get("observedAt") or event.get("announcedAt"),
                    "capturedAt": prov.get("acquiredAt") or gen_at,
                    "title": event["headline"],
                    "body": " ".join(body_parts),
                    "language": "en",
                    "admissionRole": spec["admissionRole"],
                    "metadata": {"worldLeaf": leaf_id, "nativeEventID": event["id"]},
                }, spec, gen_at))
            for gap in data.get("coverageGaps", []):
                gap_kind = "follow-through-missing" if gap.get("gapKind") == "follow-through-missing" else "bounded-scope"
                coverage_gaps.append({
                    "gapID": slugify(f"{leaf_id}-{gap['id']}"),
                    "sourceID": source_id,
                    "sourceDomainID": domain_id,
                    "leafID": leaf_id,
                    "gapKind": gap_kind,
                    "severity": "informational",
                    "description": str(gap["description"]),
                    "affectsSignalIDs": [],
                })

        items.extend(leaf_items)
        attempts.append({
            "sourceID": source_id,
            "channel": spec["channel"],
            "connector": "world-manifest",
            "attemptedAt": gen_at,
            "outcome": "acquired" if leaf_items else "empty",
            "itemCount": len(leaf_items),
        })

    # Wave-1 financial-signals remains explicitly unconfigured in registry.cue;
    # preserve its material coverage gap rather than silently omitting it.
    fin_spec = sources["sedar-capital-filings"]
    fin_ts = resolved_captured_at or "2026-11-27T15:38:05Z"
    attempts.append({
        "sourceID": fin_spec["id"],
        "channel": fin_spec["channel"],
        "connector": fin_spec["connector"],
        "attemptedAt": fin_ts,
        "outcome": "unavailable",
        "itemCount": 0,
        "errorDetail": "world.financial-signals task is research-only awaiting initial issuer universe admission.",
    })
    coverage_gaps.append({
        "gapID": "gap-financial-signals-unregistered-universe",
        "sourceID": fin_spec["id"],
        "sourceDomainID": "world.financial-signals",
        "leafID": "financial-signals",
        "gapKind": "unregistered-universe",
        "severity": "material",
        "description": "world.financial-signals has no admitted initial issuer universe or registered run yet; capital-structure corroboration is absent.",
        "affectsSignalIDs": [],
    })

    items.sort(key=lambda item: item["rawID"])
    attempts.sort(key=lambda att: att["sourceID"])
    coverage_gaps.sort(key=lambda gap: gap["gapID"])

    return {
        "schemaVersion": "factory.nlp-ingestion/v1",
        "runID": world_run_id,
        "capturedAt": fin_ts,
        "attempts": attempts,
        "items": items,
        "coverageGaps": coverage_gaps,
    }


def parse_rss_atom_feed(
    xml_text: str,
    source_spec: dict[str, Any],
    captured_at: str,
) -> list[dict[str, Any]]:
    """Parse an RSS 2.0 or Atom XML payload into normalized raw event records."""
    root = ET.fromstring(xml_text)
    items: list[dict[str, Any]] = []

    # RSS 2.0 <channel><item>
    for idx, node in enumerate(root.findall(".//item")):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        desc = (node.findtext("description") or title).strip()
        pub = (node.findtext("pubDate") or "").strip()
        if not title or not link:
            continue
        raw: dict[str, Any] = {
            "rawID": f"{source_spec['id']}-rss-{idx}-{slugify(title, 32)}",
            "sourceURL": link,
            "title": title,
            "body": desc,
        }
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}Z)?", pub):
            raw["publishedAt"] = pub
        items.append(normalize_raw_item(raw, source_spec, captured_at))

    # Atom <entry>
    atom_ns = "{http://www.w3.org/2005/Atom}"
    for idx, entry in enumerate(root.findall(f".//{atom_ns}entry")):
        title = (entry.findtext(f"{atom_ns}title") or "").strip()
        link_el = entry.find(f"{atom_ns}link")
        link = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
        body = (entry.findtext(f"{atom_ns}summary") or entry.findtext(f"{atom_ns}content") or title).strip()
        pub = (entry.findtext(f"{atom_ns}updated") or entry.findtext(f"{atom_ns}published") or "").strip()
        if not title or not link:
            continue
        raw = {
            "rawID": f"{source_spec['id']}-atom-{idx}-{slugify(title, 32)}",
            "sourceURL": link,
            "title": title,
            "body": body,
        }
        if pub:
            raw["publishedAt"] = pub
        items.append(normalize_raw_item(raw, source_spec, captured_at))

    return items


def parse_csv_grants(
    csv_text: str,
    source_spec: dict[str, Any],
    captured_at: str,
) -> list[dict[str, Any]]:
    """Parse structured proactive grant disclosure CSV rows into raw event records."""
    reader = csv.DictReader(io.StringIO(csv_text))
    items: list[dict[str, Any]] = []
    for idx, row in enumerate(reader):
        recipient = (row.get("recipient_legal_name") or row.get("recipient") or "").strip()
        program = (row.get("prog_name_en") or row.get("program") or "").strip()
        amount = (row.get("agreement_value") or row.get("amount") or "").strip()
        desc = (row.get("description_en") or row.get("description") or "").strip()
        url = (row.get("url") or source_spec["baseURL"]).strip()
        date = (row.get("agreement_start_date") or row.get("published_at") or "").strip()
        if not recipient and not desc:
            continue
        title = f"{source_spec['publisher']} grant to {recipient}: C${amount} ({program})" if amount else f"{recipient}: {program}"
        body = f"{recipient} received C${amount} under {program}. {desc}".strip()
        raw: dict[str, Any] = {
            "rawID": f"{source_spec['id']}-csv-{idx}-{slugify(recipient or program, 32)}",
            "sourceURL": url,
            "title": title,
            "body": body,
        }
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            raw["publishedAt"] = date
        items.append(normalize_raw_item(raw, source_spec, captured_at))
    return items
