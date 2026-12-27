"""Stage 2c: Structured NER, funding, engineering mechanism, constraints & spans."""

from __future__ import annotations

import re
from typing import Any

from .classify import classify_cluster
from .dedup import fold_text
from .ingest import canonical_text, slugify

KNOWN_ENTITIES: tuple[tuple[str, str, str, str], ...] = (
    ("Natural Resources Canada", "natural-resources-canada", "government-agency", "canada"),
    ("NRCan", "natural-resources-canada", "government-agency", "canada"),
    ("Innovation, Science and Economic Development Canada", "ised", "government-agency", "canada"),
    ("ISED", "ised", "government-agency", "canada"),
    ("National Research Council Canada", "nrc", "research-institution", "canada"),
    ("NRC", "nrc", "research-institution", "canada"),
    ("NSERC", "nserc", "government-agency", "canada"),
    ("Hydro-Québec", "hydro-quebec", "utility-operator", "quebec"),
    ("Hydro-Quebec", "hydro-quebec", "utility-operator", "quebec"),
    ("RECYC-QUÉBEC", "recyc-quebec", "government-agency", "quebec"),
    ("RECYC-QUEBEC", "recyc-quebec", "government-agency", "quebec"),
    ("Investissement Québec", "investissement-quebec", "government-agency", "quebec"),
    ("Federation of Canadian Municipalities", "fcm", "government-agency", "canada"),
    ("FCM", "fcm", "government-agency", "canada"),
    ("DIGITAL", "digital-canada", "funding-program", "canada"),
    ("C2MI", "c2mi", "research-institution", "quebec"),
    ("CMC Microsystems", "cmc-microsystems", "research-institution", "canada"),
    ("PME MTL", "pme-mtl", "funding-program", "montreal"),
    ("Mitacs", "mitacs", "funding-program", "canada"),
    ("FOULAB", "foulab", "makerspace", "montreal"),
    ("LESPACEMAKER", "lespacemaker", "makerspace", "montreal"),
    ("Benny Fab", "benny-fab", "makerspace", "montreal"),
    ("Repair Café Montréal", "repair-cafe-montreal", "makerspace", "montreal"),
    ("SCHMID Group", "schmid-group", "manufacturer-supplier", "international"),
    ("SCHMID", "schmid-group", "manufacturer-supplier", "international"),
    ("Northwest Territories", "northwest-territories", "government-agency", "canada"),
    ("Bruce County", "bruce-county", "government-agency", "canada"),
    ("Milton Hydro", "milton-hydro", "utility-operator", "canada"),
    ("Awesense", "awesense", "funded-company", "canada"),
    ("Deloitte", "deloitte", "other", "international"),
)

CORP_ENTITY_RE = re.compile(
    r"\b([A-ZÀ-Ý][A-Za-zÀ-ÿ0-9&'-]+(?:\s+[A-ZÀ-Ý][A-Za-zÀ-ÿ0-9&'-]+){0,4}"
    r"\s+(?:(?:Technologies|Systems|Power|Energy|Electronics|Labs|Solutions|Robotics|Diagnostics)(?:\s+(?:Inc\.|Ltd\.|Corp\.|Ltée))?|Inc\.|Ltd\.|Corp\.|Ltée))"
    r"(?!\s+(?:Innovation|Pilot|Program|Programme|Fund|Initiative|Grant|Challenge)\b)"
)

MONEY_RE = re.compile(
    r"(?P<approx>nearly\s+|approximately\s+|up to\s+|environ\s+)?"
    r"(?:(?P<prefix>C\$|CAD\s*\$?|US\$|USD\s*\$?|\$)\s*"
    r"(?P<amount>\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)"
    r"(?:\s*(?P<scale>billion|million|milliards?|millions?|M|B|k|K))?\b"
    r"|(?P<fr_amount>\d+(?:[.,]\d+)?)\s*(?P<fr_scale>millions?|milliards?)\s*(?:de\s+dollars|\$))",
    re.IGNORECASE,
)

PROGRAM_RE = re.compile(
    r"(?:through|under|via|from|dans le cadre du|par)\s+(?:the\s+|FCM['’]s\s+)?"
    r"([A-ZÀ-Ý][A-Za-zÀ-ÿ0-9&'’\-]+(?:\s+(?:[A-ZÀ-Ý][A-Za-zÀ-ÿ0-9&'’\-]+|of|and|for|de|des|du|en)){1,6}"
    r"(?:\s+(?:Fund|Program|Programme|Initiative|Library|Stream|Grant|Pathways|Challenge)))"
)

STACK_TERMS: tuple[tuple[str, str, str], ...] = (
    ("repurposed inverter", "repurposed inverter controller", "electronics-repurposing"),
    ("repurposed power module", "repurposed power module", "electronics-repurposing"),
    ("salvaged power electronics", "salvaged power electronics", "electronics-repurposing"),
    ("diagnostic test bench", "automated diagnostic test bench", "electronics-repurposing"),
    ("automated diagnostic jig", "automated diagnostic jig", "electronics-repurposing"),
    ("modular power-module", "modular power-module diagnostics", "electronics-repurposing"),
    ("SiC MOSFET", "SiC MOSFET", "power-electronics"),
    ("IGBT", "IGBT power stage", "power-electronics"),
    ("grid-forming inverter", "grid-forming inverter", "power-electronics"),
    ("bidirectional inverter", "bidirectional inverter", "power-electronics"),
    ("solid-state transformer", "solid-state transformer", "power-electronics"),
    ("power electronics", "power electronics", "power-electronics"),
    ("thermal sensing", "distributed thermal sensing", "thermal-management"),
    ("thermal monitoring", "transformer thermal monitoring", "thermal-management"),
    ("harmonic sensing", "harmonic distortion sensing", "sensing-controls"),
    ("edge telemetry", "edge telemetry node", "sensing-controls"),
    ("edge sensor", "edge sensor node", "sensing-controls"),
    ("STM32", "STM32 MCU", "sensing-controls"),
    ("ESP32", "ESP32 telemetry MCU", "sensing-controls"),
    ("RP2040", "RP2040 controller", "sensing-controls"),
    ("CAN bus", "CAN bus interface", "sensing-controls"),
    ("digital twin", "grid-planning digital twin", "grid-control"),
    ("distribution flexibility", "distribution flexibility control", "grid-control"),
    ("load-shifting controller", "load-shifting controller", "grid-control"),
    ("through-glass vias", "through-glass vias (TGV)", "advanced-packaging"),
    ("bottom-up electrodeposition", "bottom-up copper electrodeposition", "advanced-packaging"),
    ("glass-core substrates", "glass-core substrates", "advanced-packaging"),
    ("battery energy storage", "battery energy storage system", "energy-storage"),
    ("second-life battery", "second-life battery pack", "energy-storage"),
    ("BMS", "battery management system (BMS)", "energy-storage"),
    ("MPPT", "MPPT power controller", "power-electronics"),
)

CONSTRAINT_RULES: tuple[tuple[str, str, str, str, tuple[str, ...]], ...] = (
    (
        "supply-chain",
        "high",
        "observed-bottleneck",
        "Distribution transformer and switchgear procurement lead-time bottleneck",
        ("transformer shortage", "transformer lead time", "switchgear lead time", "18-to-36", "24-to-36", "36-month"),
    ),
    (
        "supply-chain",
        "moderate",
        "observed-bottleneck",
        "Component supply-chain and procurement lead-time bottleneck",
        ("lead time", "lead-time", "procurement delay", "supply-chain bottleneck", "supply chain bottleneck"),
    ),
    (
        "energy",
        "high",
        "observed-bottleneck",
        "Winter peak substation thermal overload and distribution feeder congestion",
        ("thermal overload", "winter peak", "substation capacity", "feeder congestion", "interconnection backlog", "interconnection queue", "grid congestion", "peak-load bottleneck"),
    ),
    (
        "physical",
        "moderate",
        "observed-bottleneck",
        "Thermal stress, harmonic instability, or fabrication defect risk",
        ("void defect", "void formation", "thermal stress", "thermal runaway", "harmonic distortion", "insulation degradation", "yield loss", "component failure"),
    ),
    (
        "regulatory",
        "moderate",
        "reported-risk",
        "Safety certification and e-waste qualification testing bottleneck",
        ("certification barrier", "csa", "ul certification", "regulatory bottleneck", "compliance testing", "permitting delay", "qualification backlog"),
    ),
    (
        "deployment",
        "moderate",
        "observed-bottleneck",
        "Manual diagnostics, field retrofit downtime, or unverified volume qualification",
        ("manual teardown", "diagnostic bottleneck", "retrofit downtime", "commissioning delay", "volume yield", "independent qualification", "testing throughput"),
    ),
    (
        "workforce",
        "moderate",
        "reported-risk",
        "Specialized technician and field engineering workforce bottleneck",
        ("technician shortage", "skilled labor", "workforce bottleneck", "shortage of qualified"),
    ),
    (
        "capital-follow-through",
        "low",
        "follow-through-gap",
        "Funding announcement lacks verified disbursement or physical deployment follow-through",
        ("not yet disbursed", "expenditure", "planning only", "planning and risk assessment", "outside the release"),
    ),
)

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def make_span(raw_item: dict[str, Any], quote: str, field: str) -> dict[str, Any] | None:
    """Locate a verbatim quote inside canonical_text(raw_item) with verified offsets."""
    text = canonical_text(raw_item["title"], raw_item["body"])
    idx = text.find(quote)
    if idx < 0:
        return None
    end = idx + len(quote)
    if end <= idx:
        return None
    return {
        "quote": text[idx:end],
        "sourceURL": raw_item["sourceURL"],
        "rawID": raw_item["rawID"],
        "charStart": idx,
        "charEnd": end,
        "field": field,
    }


def extract_entities(
    primary: dict[str, Any],
    members: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    entities_by_key: dict[str, dict[str, Any]] = {}
    spans: list[dict[str, Any]] = []

    for raw in members:
        text = canonical_text(raw["title"], raw["body"])
        for surface, canon_key, role, jurisdiction in KNOWN_ENTITIES:
            match = re.search(rf"\b{re.escape(surface)}\b", text)
            if match:
                if canon_key not in entities_by_key:
                    entities_by_key[canon_key] = {
                        "name": surface,
                        "canonicalKey": canon_key,
                        "role": role,
                        "jurisdiction": jurisdiction,
                    }
                span = make_span(raw, match.group(0), "entity")
                if span:
                    spans.append(span)

        for match in CORP_ENTITY_RE.finditer(text):
            name = match.group(1).strip()
            canon_key = slugify(name, 48)
            if canon_key not in entities_by_key:
                role = "funded-company" if any(
                    kw in fold_text(text) for kw in ("grant", "funding", "award", "million", "subvention", "pilot")
                ) else "manufacturer-supplier"
                jurisdiction = "quebec" if any(
                    kw in fold_text(text) for kw in ("quebec", "montreal", "bromont", "laval", "sherbrooke")
                ) else "canada"
                entities_by_key[canon_key] = {
                    "name": name,
                    "canonicalKey": canon_key,
                    "role": role,
                    "jurisdiction": jurisdiction,
                }
            span = make_span(raw, match.group(0), "entity")
            if span:
                spans.append(span)

    if not entities_by_key:
        pub = primary["publisher"]
        entities_by_key[slugify(pub, 48)] = {
            "name": pub,
            "canonicalKey": slugify(pub, 48),
            "role": "other",
            "jurisdiction": "unknown",
        }
        span = make_span(primary, primary["title"], "entity")
        if span:
            spans.append(span)

    ordered = [entities_by_key[k] for k in sorted(entities_by_key)]
    return ordered, spans


def extract_funding(
    primary: dict[str, Any],
    members: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    spans: list[dict[str, Any]] = []
    for raw in members:
        text = canonical_text(raw["title"], raw["body"])
        lowered = fold_text(text)
        money_match = MONEY_RE.search(text)
        prog_match = PROGRAM_RE.search(text)
        has_funding_lexeme = any(
            kw in lowered
            for kw in (
                "grant", "funding", "award", "contribution", "subvention",
                "million", "investment", "procurement", "tender", "capital",
                "green municipal fund", "innovation program", "financing",
            )
        )
        if not money_match and not prog_match and not has_funding_lexeme:
            continue

        instrument = "other-public-support"
        if "grant" in lowered or "subvention" in lowered or "green municipal fund" in lowered:
            instrument = "grant"
        elif "contribution" in lowered:
            instrument = "contribution"
        elif "tax credit" in lowered or "sr&ed" in lowered or "credit d'impot" in lowered:
            instrument = "tax-credit"
        elif "procurement" in lowered or "tender" in lowered or "appel d'offres" in lowered:
            instrument = "procurement"
        elif "loan" in lowered or "pret" in lowered:
            instrument = "loan"
        elif "equity" in lowered or "series a" in lowered or "seed round" in lowered:
            instrument = "private-capital"
        elif "partner" in lowered or "consortium" in lowered:
            instrument = "partnership"

        follow_through = "announcement-only"
        if "commissioned" in lowered or "deployed" in lowered:
            follow_through = "deployment"
        elif "audited expenditure" in lowered:
            follow_through = "expenditure"
        elif "disbursed" in lowered:
            follow_through = "disbursement"
        elif "awarded" in lowered or "grant" in lowered:
            follow_through = "award"

        signal: dict[str, Any] = {
            "instrument": instrument,
            "priorityWeightOnly": True,
            "followThroughStage": follow_through,
        }
        if prog_match:
            signal["program"] = prog_match.group(1).strip()
            prog_span = make_span(raw, prog_match.group(0), "funding")
            if prog_span:
                spans.append(prog_span)

        if money_match:
            raw_amt = money_match.group("amount") or money_match.group("fr_amount")
            scale = (money_match.group("scale") or money_match.group("fr_scale") or "").lower()
            prefix = (money_match.group("prefix") or "CAD").upper()
            val = float(raw_amt.replace(",", "." if money_match.group("fr_amount") else ""))
            if scale.startswith("b") or scale.startswith("milliard"):
                val *= 1_000_000_000.0
            elif scale.startswith("m"):
                val *= 1_000_000.0
            elif scale == "k":
                val *= 1_000.0
            currency = "USD" if "US" in prefix else "CAD"
            amount_obj: dict[str, Any] = {"value": round(val, 2), "currency": currency}
            if money_match.group("approx"):
                amount_obj["approximate"] = True
            signal["amount"] = amount_obj
            money_span = make_span(raw, money_match.group(0), "funding")
            if money_span:
                spans.append(money_span)

        if raw.get("publishedAt"):
            signal["announcedDate"] = raw["publishedAt"]

        if not spans:
            fallback = make_span(raw, raw["title"], "funding")
            if fallback:
                spans.append(fallback)
        return signal, spans

    return None, []


def extract_engineering_mechanism(
    primary: dict[str, Any],
    members: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Extract an admitted engineering mechanism only from non-discovery sources."""
    if primary["admissionRole"] == "discovery-only":
        return None, []

    admitted_members = [m for m in members if m["admissionRole"] != "discovery-only"]
    best_stack: list[str] = []
    best_surface: str | None = None
    best_sentence: str | None = None
    best_raw: dict[str, Any] | None = None

    for raw in admitted_members:
        text = canonical_text(raw["title"], raw["body"])
        sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
        for sent in sentences:
            folded = fold_text(sent)
            matched_stack: list[str] = []
            matched_surface: str | None = None
            for needle, canonical_tech, surface in STACK_TERMS:
                if fold_text(needle) in folded:
                    if canonical_tech not in matched_stack:
                        matched_stack.append(canonical_tech)
                    if matched_surface is None:
                        matched_surface = surface
            if matched_stack and len(matched_stack) > len(best_stack):
                best_stack = matched_stack
                best_surface = matched_surface
                best_sentence = sent
                best_raw = raw

    if not best_stack or not best_sentence or not best_raw or not best_surface:
        return None, []

    folded_doc = fold_text(canonical_text(best_raw["title"], best_raw["body"]))
    pilot_stage = "research"
    if any(kw in folded_doc for kw in ("commercial", "product-release", "launched", "volume production")):
        pilot_stage = "commercial-deployment"
    elif any(kw in folded_doc for kw in ("bench prototype", "bench-prototype", "test jig", "diagnostic jig")):
        pilot_stage = "bench-prototype"
    elif any(kw in folded_doc for kw in ("pilot", "field trial", "substation trial", "projet pilote")):
        pilot_stage = "pilot"

    if best_raw["sourceCategory"] == "engineering-industrial" and best_raw["admissionRole"] == "primary-record":
        basis = "primary-technical-source"
    elif "manufacturer" in folded_doc or "schmid" in folded_doc or best_raw["channel"] == "issuer-news-release":
        basis = "manufacturer-release"
    else:
        basis = "institutional-pilot-record"

    mechanism = {
        "summary": best_sentence,
        "surface": best_surface,
        "technicalStack": best_stack,
        "pilotStage": pilot_stage,
        "admittedEvidenceBasis": basis,
    }
    span = make_span(best_raw, best_sentence, "engineering_mechanism")
    return mechanism, ([span] if span else [])


def extract_constraints(
    members: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    constraints: list[dict[str, Any]] = []
    choke_points: list[str] = []
    spans: list[dict[str, Any]] = []
    seen_categories: set[str] = set()

    for raw in members:
        text = canonical_text(raw["title"], raw["body"])
        sentences = [s.strip() for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
        for sent in sentences:
            folded = fold_text(sent)
            for category, severity, epistemic_state, default_choke, keywords in CONSTRAINT_RULES:
                if category in seen_categories:
                    continue
                hit = next((kw for kw in keywords if kw in folded), None)
                if not hit:
                    continue
                seen_categories.add(category)
                constraints.append({
                    "category": category,
                    "description": sent,
                    "chokePoint": default_choke,
                    "severity": severity,
                    "epistemicState": epistemic_state,
                })
                if default_choke not in choke_points:
                    choke_points.append(default_choke)
                c_span = make_span(raw, sent, "reality_constraint")
                if c_span:
                    spans.append(c_span)
                # Anchor a specific choke-point span on the triggering phrase when verbatim.
                m = re.search(re.escape(hit), sent, re.IGNORECASE)
                if m:
                    cp_span = make_span(raw, m.group(0), "choke_point")
                    if cp_span:
                        spans.append(cp_span)

    return constraints, choke_points, spans


def dedup_spans(spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, int, int, str]] = set()
    unique: list[dict[str, Any]] = []
    for sp in spans:
        key = (sp["rawID"], sp["charStart"], sp["charEnd"], sp["field"])
        if key not in seen:
            seen.add(key)
            unique.append(sp)
    unique.sort(key=lambda sp: (sp["rawID"], sp["charStart"], sp["charEnd"], sp["field"]))
    return unique


def extract_signal_record(
    cluster: dict[str, Any],
    items_by_id: dict[str, dict[str, Any]],
    source_specs: dict[str, dict[str, Any]],
    leaf_activation: dict[str, dict[str, Any]],
    *,
    run_id: str,
    run_gap_ids: list[str],
) -> dict[str, Any]:
    """Extract a structured, grounded #NLPSignalRecord from a canonical event cluster."""
    primary = items_by_id[cluster["primaryRawID"]]
    members = [primary] + [
        items_by_id[rid] for rid in cluster["memberRawIDs"] if rid != primary["rawID"]
    ]

    leaf_ids, themes = classify_cluster(members, source_specs)
    entities, entity_spans = extract_entities(primary, members)
    funding, funding_spans = extract_funding(primary, members)
    mechanism, mechanism_spans = extract_engineering_mechanism(primary, members)
    constraints, choke_points, constraint_spans = extract_constraints(members)

    all_spans = dedup_spans(entity_spans + funding_spans + mechanism_spans + constraint_spans)
    if not all_spans:
        fallback = make_span(primary, primary["title"], "general")
        if fallback:
            all_spans = [fallback]

    technical_constraints = [c for c in constraints if c["category"] != "capital-follow-through"]
    has_mech = mechanism is not None and any(s["field"] == "engineering_mechanism" for s in all_spans)
    has_problem = bool(technical_constraints) and bool(choke_points) and any(
        s["field"] in ("reality_constraint", "choke_point") for s in all_spans
    )
    poc_leaf_allowed = any(
        leaf_activation.get(lid, {}).get("pocHandoffAllowed", False) for lid in leaf_ids
    )

    # Funding raises priority weight only — never substitutes for mechanism + problem.
    priority = 10.0
    if has_mech:
        priority += 35.0
    if has_problem:
        priority += 30.0
        if any(c["severity"] == "high" for c in technical_constraints):
            priority += 5.0
    if cluster["sourceCount"] > 1:
        priority += 5.0
    if funding is not None:
        amt = (funding.get("amount") or {}).get("value", 0.0)
        if amt >= 1_000_000:
            priority += 15.0
        elif amt > 0:
            priority += 10.0
        else:
            priority += 5.0
    priority = round(min(priority, 100.0), 2)

    if has_mech and has_problem and poc_leaf_allowed:
        disposition = "poc-candidate"
    elif has_mech or has_problem:
        disposition = "investigate"
    elif funding is not None:
        disposition = "track"
    else:
        disposition = "low-relevance"

    record: dict[str, Any] = {
        "signalID": slugify(f"sig-{cluster['primaryRawID']}", 96),
        "clusterID": cluster["clusterID"],
        "runID": run_id,
        "leafIDs": leaf_ids,
        "themes": themes,
        "headline": cluster["canonicalHeadline"],
        "entities": entities,
        "reality_constraints": constraints,
        "choke_points": choke_points,
        "evidence_spans": all_spans,
        "disposition": disposition,
        "priorityScore": priority,
        "coverageGapIDs": list(run_gap_ids),
    }
    if funding is not None:
        record["funding_or_capital_signal"] = funding
    if mechanism is not None:
        record["engineering_mechanism"] = mechanism

    return record
