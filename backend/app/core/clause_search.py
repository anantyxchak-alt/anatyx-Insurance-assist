"""Hybrid Clause Search (Full-Text Keyword + Semantic Vector via RRF).

In production with Postgres + pgvector + Gemini embeddings, queries run against
`policy_clauses.embedding` (HNSW cosine) and `policy_clauses.fts_vector` (GIN).
Locally (zero external deps), this module runs the exact same Reciprocal Rank
Fusion (RRF) pipeline over BM25-style keyword scoring + token-cosine similarity
so unit tests and demo mode work identically without API keys or Docker.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any


TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "not", "but", "into", "per", "day", "days", "rs", "inr",
    "under", "shall", "may", "any", "all", "will", "its", "their", "such",
}


def _tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if len(t) > 1 and t not in STOPWORDS]


def _cosine_counter(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    common = set(a) & set(b)
    if not common:
        return 0.0
    dot = sum(a[t] * b[t] for t in common)
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _fts_score(query_tokens: list[str], clause: dict[str, Any]) -> float:
    """Keyword + exact domain-phrase boost (mirrors Postgres ts_rank)."""
    if not query_tokens:
        return 0.0
    kw_set = set(_tokenize(" ".join(clause.get("keywords", []))))
    title_set = set(_tokenize(clause.get("title", "")))
    body_counts = Counter(_tokenize(clause.get("text", "")))
    score = 0.0
    for tok in query_tokens:
        if tok in kw_set:
            score += 3.0
        if tok in title_set:
            score += 2.0
        if tok in body_counts:
            score += min(body_counts[tok], 3) * 0.6
    return score


def hybrid_search_clauses(
    query_text: str,
    clauses: list[dict[str, Any]],
    category_hint: str | None = None,
    room_exceeded: bool = False,
    top_k: int = 3,
    min_score: float = 0.012,
) -> list[dict[str, Any]]:
    """Rank policy clauses using Reciprocal Rank Fusion over FTS + vector similarity."""
    if category_hint == "unknown":
        # Intentionally return no match when extraction says unknown item with no clause hit
        strict_tokens = _tokenize(query_text)
        has_strong_hit = any(
            _fts_score(strict_tokens, c) >= 4.0 for c in clauses
        )
        if not has_strong_hit:
            return []

    query_tokens = _tokenize(query_text)
    if category_hint and category_hint != "unknown":
        query_tokens.extend(_tokenize(category_hint.replace("_", " ")))
    q_vec = Counter(query_tokens)

    fts_scored: list[tuple[str, float]] = []
    vec_scored: list[tuple[str, float]] = []

    for c in clauses:
        cid = c["clause_code"]
        fts = _fts_score(query_tokens, c)
        c_text = f"{c.get('title', '')} {' '.join(c.get('keywords', []))} {c.get('text', '')}"
        vec = _cosine_counter(q_vec, Counter(_tokenize(c_text)))
        if category_hint and c.get("category") == category_hint:
            fts += 4.5
            vec += 0.25
        # When room cap is exceeded, promote proportionate deduction clause for linked fees
        if room_exceeded and category_hint == "professional_fee" and c.get("rule_type") == "proportionate":
            fts += 6.0
            vec += 0.35
        fts_scored.append((cid, fts))
        vec_scored.append((cid, vec))

    fts_ranked = [cid for cid, sc in sorted(fts_scored, key=lambda x: x[1], reverse=True) if sc > 0]
    vec_ranked = [cid for cid, sc in sorted(vec_scored, key=lambda x: x[1], reverse=True) if sc > 0.05]

    k_rrf = 60
    rrf_scores: dict[str, float] = {}
    match_types: dict[str, set[str]] = {}

    for rank, cid in enumerate(fts_ranked, start=1):
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (k_rrf + rank)
        match_types.setdefault(cid, set()).add("fts")

    for rank, cid in enumerate(vec_ranked, start=1):
        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (k_rrf + rank)
        match_types.setdefault(cid, set()).add("vector")

    clause_map = {c["clause_code"]: c for c in clauses}
    results: list[dict[str, Any]] = []
    for cid, score in sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True):
        if score < min_score:
            continue
        base = dict(clause_map[cid])
        mtypes = match_types.get(cid, set())
        base["match_type"] = "hybrid" if len(mtypes) == 2 else next(iter(mtypes), "fts")
        base["relevance_score"] = round(score, 5)
        results.append(base)
        if len(results) >= top_k:
            break

    return results


def match_clauses_for_bill(
    bill_items: list[dict[str, Any]],
    clauses: list[dict[str, Any]],
    policy_limits: dict[str, Any],
    daily_room_rate: float | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Match the best policy clauses for every line item in a bill."""
    room_cap = float(policy_limits.get("room_rent_daily_cap") or 0)
    inferred_rate = daily_room_rate
    if inferred_rate is None:
        for item in bill_items:
            if item.get("category") == "room_rent":
                inferred_rate = float(item.get("unit_price") or 0)
                break
    room_exceeded = (
        bool(policy_limits.get("proportionate_deduction_applies", True))
        and room_cap > 0
        and inferred_rate is not None
        and inferred_rate > room_cap
    )

    out: dict[str, list[dict[str, Any]]] = {}
    for item in bill_items:
        room_linked = bool(item.get("room_linked", False))
        hits = hybrid_search_clauses(
            query_text=item.get("description", ""),
            clauses=clauses,
            category_hint=item.get("category"),
            room_exceeded=(room_exceeded and room_linked),
            top_k=3,
        )
        out[str(item["id"])] = hits
    return out
