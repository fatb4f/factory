"""Stage 2b: Bilingual EN/FR leaf routing and priority theme classification."""

from __future__ import annotations

from typing import Any

from .dedup import fold_text

THEME_PATTERNS: dict[str, tuple[str, ...]] = {
    "ai": (
        "artificial intelligence", "intelligence artificielle", "machine learning",
        "ai compute", "inference", "digital twin", "jumeau numerique", "neural",
        "edge ai", "predictive maintenance",
    ),
    "climate-readiness": (
        "climate adaptation", "adaptation climatique", "resilience", "flood",
        "wildfire", "extreme heat", "ice storm", "verglas", "green municipal fund",
        "hazard", "climate-resilient", "electrical resilience",
    ),
    "clean-energy": (
        "clean energy", "energie propre", "renewable", "renouvelable", "hydro-quebec",
        "hydroelectricity", "electrification", "energy storage", "stockage d'energie",
        "bess", "solar", "wind", "microgrid", "flexibility market",
    ),
    "electronics-repurposing": (
        "repurpos", "salvag", "refurbish", "circular electronics", "e-waste",
        "dechets electroniques", "second-life", "seconde vie", "recondition",
        "remanufac", "power module recovery", "recuperation electronique", "repair cafe",
        "reparathon", "teardown", "induction",
    ),
    "r-and-d": (
        "r&d", "research and development", "recherche et developpement", "pilot",
        "projet pilote", "prototype", "bench test", "laboratory", "nserc", "nrc",
        "mitacs", "innovation", "commercialization", "qualification",
    ),
    "grid-power": (
        "transformer", "transformateur", "substation", "poste de distribution",
        "switchgear", "inverter", "onduleur", "power electronics", "electronique de puissance",
        "distribution grid", "reseau de distribution", "interconnection", "harmonic",
        "winter peak", "pointe hivernale", "sic mosfet", "igbt", "voltage regulation",
    ),
    "advanced-packaging": (
        "through-glass via", "tgv", "advanced packaging", "glass-core", "semiconductor",
        "semiconducteur", "electrodeposition", "cleanroom", "c2mi", "cmc microsystems",
        "wafer", "substrate", "pcb",
    ),
    "critical-minerals": (
        "critical mineral", "mineraux critiques", "drill core", "lithium", "graphite",
        "cobalt", "nickel", "rare earth", "mineral exploration",
    ),
}

LEAF_PATTERNS: dict[str, tuple[str, ...]] = {
    "industrial-signals": (
        "grant", "funding", "award", "contribution", "procurement", "tender",
        "capacity expansion", "facility", "manufacturing", "subvention", "investissement",
        "million", "partner", "pilot project", "announced",
    ),
    "industrial-constraints": (
        "bottleneck", "choke point", "shortage", "lead time", "lead-time", "overload",
        "congestion", "delay", "backlog", "constraint", "penurie", "delai",
        "surcharge", "certification barrier", "compliance bottleneck", "curtailment",
        "supply-chain", "supply chain",
    ),
    "engineering-signals": (
        "inverter", "mosfet", "igbt", "stm32", "esp32", "rp2040", "nrf52", "fpga",
        "through-glass via", "electrodeposition", "digital twin", "harmonic",
        "thermal sensing", "power electronics", "test bench", "diagnostic jig",
        "controller", "firmware", "telemetry", "prototype", "mechanism", "substrate",
    ),
    "canada-clean-energy": (
        "hydro-quebec", "clean energy", "renewable", "grid modernization",
        "distribution flexibility", "electrification", "energy storage", "ontario",
        "quebec", "utility", "substation", "microgrid",
    ),
    "canada-climate-readiness": (
        "climate adaptation", "adaptation plan", "green municipal fund", "resilience",
        "flood", "wildfire", "storm", "extreme heat", "verglas",
    ),
    "financial-signals": (
        "sedar", "filing", "earnings", "backlog", "debt facility", "equity",
        "capital structure", "guidance", "issuer", "project finance",
    ),
    "montreal-maker-resources": (
        "foulab", "lespacemaker", "benny fab", "repair cafe", "makerspace",
        "hackerspace", "reparathon", "fabricatheque",
    ),
}

DOMAIN_TO_LEAF = {
    "world.industrial-signals": "industrial-signals",
    "world.industrial-constraints": "industrial-constraints",
    "world.engineering-signals": "engineering-signals",
    "world.canada-clean-energy": "canada-clean-energy",
    "world.canada-climate-readiness": "canada-climate-readiness",
    "world.financial-signals": "financial-signals",
    "monitoring.montreal-maker-resources": "montreal-maker-resources",
}


def classify_cluster(
    cluster_items: list[dict[str, Any]],
    source_specs: dict[str, dict[str, Any]],
) -> tuple[list[str], list[str]]:
    """Map a canonical event cluster to monitoring leaves and priority themes."""
    combined_text = fold_text(
        " ".join(f"{item['title']} {item['body']}" for item in cluster_items)
    )

    leaf_scores: dict[str, int] = {}
    for item in cluster_items:
        domain_leaf = DOMAIN_TO_LEAF.get(item["sourceDomainID"])
        if domain_leaf:
            leaf_scores[domain_leaf] = leaf_scores.get(domain_leaf, 0) + 3
        spec = source_specs.get(item["sourceID"])
        if spec:
            for target_leaf in spec.get("targetLeaves", []):
                leaf_scores[target_leaf] = leaf_scores.get(target_leaf, 0) + 1

    for leaf_id, phrases in LEAF_PATTERNS.items():
        hits = sum(1 for phrase in phrases if phrase in combined_text)
        if hits >= 2:
            leaf_scores[leaf_id] = leaf_scores.get(leaf_id, 0) + hits * 2

    ranked_leaves = [
        leaf_id
        for leaf_id, score in sorted(leaf_scores.items(), key=lambda kv: (-kv[1], kv[0]))
        if score >= 3
    ]
    if not ranked_leaves:
        fallback = next(iter(sorted(leaf_scores.keys())), "industrial-signals")
        ranked_leaves = [fallback]

    theme_scores: dict[str, int] = {}
    for theme, phrases in THEME_PATTERNS.items():
        hits = sum(1 for phrase in phrases if phrase in combined_text)
        if hits > 0:
            theme_scores[theme] = hits

    ranked_themes = [
        theme
        for theme, _ in sorted(theme_scores.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    if not ranked_themes:
        # Fall back to the primary source's declared themes.
        primary = cluster_items[0]
        spec = source_specs.get(primary["sourceID"], {})
        ranked_themes = list(spec.get("themes", ["r-and-d"]))

    return ranked_leaves, ranked_themes
