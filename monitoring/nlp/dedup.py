"""Stage 2a: Syndication deduplication and canonical event clustering."""

from __future__ import annotations

import re
import unicodedata
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROLE_RANK = {
    "primary-record": 0,
    "measurement": 1,
    "asserted-event": 2,
    "discovery-only": 3,
}

STOPWORDS = frozenset({
    # English
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "into", "is", "it", "its", "of", "on", "or", "that", "the", "their", "this",
    "to", "was", "were", "will", "with", "announced", "announces", "reports", "reported",
    "new", "over", "under", "through", "across", "near", "nearly",
    # French
    "au", "aux", "avec", "ce", "ces", "dans", "de", "des", "du", "en", "et", "la",
    "le", "les", "par", "pour", "que", "qui", "sur", "un", "une", "annonce", "annoncee",
})

TRACKING_PARAMS = frozenset({
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source",
})

DATELINE_RE = re.compile(
    r"^(?:[A-Z][A-Z\s,.-]{2,35}\s*(?:/CNW/|/Newswire/|\(CNW\)|—|--|-)\s*)",
)


def canonicalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = parts.path.rstrip("/") or "/"
    query_pairs = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS
    ]
    query_pairs.sort()
    return urlunsplit((scheme, netloc, path, urlencode(query_pairs), ""))


def fold_text(text: str) -> str:
    cleaned = DATELINE_RE.sub("", text.strip())
    normalized = unicodedata.normalize("NFKD", cleaned)
    ascii_only = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return ascii_only.lower()


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", fold_text(text))
    return [tok for tok in tokens if len(tok) > 1 and tok not in STOPWORDS]


def shingles(tokens: list[str], n: int = 2) -> set[str]:
    if len(tokens) < n:
        return set(tokens)
    return {" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def numeric_anchors(text: str) -> set[str]:
    """Extract normalized numeric/funding anchors like 29.2, 4.8, 105000, 50."""
    raw_nums = re.findall(r"\b\d+(?:[.,]\d+)?\b", text)
    anchors: set[str] = set()
    for num in raw_nums:
        # Ignore plain years like 2025/2026 to avoid false cross-event matches.
        if re.fullmatch(r"20\d{2}", num):
            continue
        anchors.add(num.replace(",", ""))
    return anchors


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / len(union)


def pairwise_similarity(left: dict[str, Any], right: dict[str, Any]) -> tuple[str, float]:
    """Compute deduplication method and similarity score between two raw items."""
    if left["rawSHA256"] == right["rawSHA256"]:
        return ("exact-hash", 1.0)

    left_title_tokens = tokenize(left["title"])
    right_title_tokens = tokenize(right["title"])
    title_sim = jaccard(set(left_title_tokens), set(right_title_tokens))

    if canonicalize_url(left["sourceURL"]) == canonicalize_url(right["sourceURL"]):
        # Distinguish syndicated duplicates of the same event from multi-project
        # omnibus announcements sharing one URL.
        if title_sim >= 0.45:
            return ("url-canonical", round(max(0.95, title_sim), 4))
        return ("distinct", round(title_sim, 4))

    left_body_tokens = tokenize(left["body"])
    right_body_tokens = tokenize(right["body"])
    body_unigram_sim = jaccard(set(left_body_tokens), set(right_body_tokens))
    body_bigram_sim = jaccard(shingles(left_body_tokens, 2), shingles(right_body_tokens, 2))

    left_anchors = numeric_anchors(left["title"] + " " + left["body"])
    right_anchors = numeric_anchors(right["title"] + " " + right["body"])
    anchor_sim = jaccard(left_anchors, right_anchors) if (left_anchors and right_anchors) else body_unigram_sim

    combined = (
        0.45 * title_sim
        + 0.30 * body_unigram_sim
        + 0.15 * body_bigram_sim
        + 0.10 * anchor_sim
    )
    return ("token-jaccard-similarity", round(combined, 4))


def cluster_raw_items(
    items: list[dict[str, Any]],
    *,
    similarity_threshold: float = 0.46,
) -> list[dict[str, Any]]:
    """Collapse syndicated duplicates into deterministic canonical event clusters."""
    if not items:
        return []

    ordered = sorted(items, key=lambda item: item["rawID"])
    n = len(ordered)
    parent = list(range(n))

    def find(idx: int) -> int:
        while parent[idx] != idx:
            parent[idx] = parent[parent[idx]]
            idx = parent[idx]
        return idx

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    edge_evidence: dict[tuple[int, int], tuple[str, float]] = {}
    for i in range(n):
        for j in range(i + 1, n):
            method, score = pairwise_similarity(ordered[i], ordered[j])
            if method in ("exact-hash", "url-canonical") or (
                method == "token-jaccard-similarity" and score >= similarity_threshold
            ):
                union(i, j)
                edge_evidence[(i, j)] = (method, score)

    groups: dict[int, list[int]] = {}
    for idx in range(n):
        groups.setdefault(find(idx), []).append(idx)

    clusters: list[dict[str, Any]] = []
    for member_indices in groups.values():
        members = [ordered[idx] for idx in member_indices]
        # Prefer authoritative primary records over discovery-only syndication.
        members_ranked = sorted(
            members,
            key=lambda m: (
                ROLE_RANK.get(m["admissionRole"], 9),
                m.get("publishedAt", "9999-99-99"),
                m["rawID"],
            ),
        )
        primary = members_ranked[0]
        member_ids = sorted(m["rawID"] for m in members)

        if len(members) == 1:
            dedup_method = "singleton"
            sim_score = 1.0
        else:
            relevant_edges = [
                edge_evidence[(i, j)]
                for i in member_indices
                for j in member_indices
                if i < j and (i, j) in edge_evidence
            ]
            # Pick the strongest clustering method observed inside the component.
            method_priority = {"exact-hash": 0, "url-canonical": 1, "token-jaccard-similarity": 2}
            relevant_edges.sort(key=lambda pair: (method_priority.get(pair[0], 9), -pair[1]))
            dedup_method, sim_score = relevant_edges[0]

        clusters.append({
            "clusterID": f"cluster-{primary['rawID']}"[:96].strip("-"),
            "canonicalHeadline": primary["title"],
            "primaryRawID": primary["rawID"],
            "memberRawIDs": member_ids,
            "dedupMethod": dedup_method,
            "similarityScore": sim_score,
            "sourceCount": len(member_ids),
        })

    clusters.sort(key=lambda c: c["clusterID"])
    return clusters
