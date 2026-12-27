"""Hybrid Clause Search (Full-Text Keyword + Semantic Vector via RRF).

Supports:
1. Production PostgreSQL + pgvector HNSW cosine similarity + GIN tsvector FTS
   when `DATABASE_URL` is Postgres and embeddings are stored (`pgvector_hybrid_search`).
2. Local deterministic RRF pipeline over keyword scoring + token-cosine similarity
   with a strict weak-match cutoff so irrelevant items return `[]` (`needs_checking`)
   instead of forcing a bad clause match.
"""

from __future__ import annotations

import math
import os
import re
from collections import Counter
from typing import Any

from app.core.item_classifier import (
    apply_deterministic_rules,
    is_exclusion_term,
    is_explicit_modern_trigger,
)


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


def pgvector_hybrid_search(
    query_text: str,
    query_embedding: list[float],
    case_id: str,
    *,
    database_url: str | None = None,
    top_k: int = 3,
    min_cosine_similarity: float = 0.45,
) -> list[dict[str, Any]]:
    """Run real pgvector cosine + Postgres GIN full-text search fused via RRF."""
    db_url = (database_url or os.getenv("DATABASE_URL", "")).strip()
    if not db_url.startswith(("postgresql://", "postgres://")) or not query_embedding:
        return []

    import psycopg  # type: ignore
    from psycopg.rows import dict_row  # type: ignore

    vec_literal = "[" + ",".join(f"{float(v):.6f}" for v in query_embedding) + "]"
    sql = """
    WITH vec AS (
        SELECT id, clause_code, title, category, rule_type, page_number, raw_text, keywords_json,
               1 - (embedding <=> %s::vector) AS cosine_sim,
               ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector) AS rank
        FROM policy_clauses
        WHERE case_id = %s AND embedding IS NOT NULL
        ORDER BY embedding <=> %s::vector
        LIMIT 10
    ),
    fts AS (
        SELECT id, ts_rank(fts_vector, plainto_tsquery('english', %s)) AS fts_rank,
               ROW_NUMBER() OVER (ORDER BY ts_rank(fts_vector, plainto_tsquery('english', %s)) DESC) AS rank
        FROM policy_clauses
        WHERE case_id = %s AND fts_vector @@ plainto_tsquery('english', %s)
        LIMIT 10
    )
    SELECT v.clause_code, v.title, v.category, v.rule_type, v.page_number, v.raw_text AS text,
           v.cosine_sim,
           COALESCE(1.0 / (60 + v.rank), 0) + COALESCE(1.0 / (60 + f.rank), 0) AS rrf_score,
           CASE WHEN f.id IS NOT NULL THEN 'hybrid' ELSE 'vector' END AS match_type
    FROM vec v
    LEFT JOIN fts f ON f.id = v.id
    WHERE v.cosine_sim >= %s
    ORDER BY rrf_score DESC
    LIMIT %s
    """
    with psycopg.connect(db_url, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    vec_literal,
                    vec_literal,
                    case_id,
                    vec_literal,
                    query_text,
                    query_text,
                    case_id,
                    query_text,
                    min_cosine_similarity,
                    top_k,
                ),
            )
            rows = cur.fetchall()

    return [
        {
            "clause_code": r["clause_code"],
            "title": r["title"],
            "category": r["category"],
            "rule_type": r["rule_type"],
            "page_number": r["page_number"],
            "text": r["text"],
            "match_type": r["match_type"],
            "relevance_score": round(float(r["rrf_score"]), 5),
            "cosine_similarity": round(float(r["cosine_sim"]), 4),
        }
        for r in rows
    ]


def hybrid_search_clauses(
    query_text: str,
    clauses: list[dict[str, Any]],
    category_hint: str | None = None,
    room_exceeded: bool = False,
    top_k: int = 3,
    min_score: float = 0.012,
    min_raw_fts: float = 1.2,
    min_raw_vec: float = 0.12,
) -> list[dict[str, Any]]:
    """Rank policy clauses using RRF over FTS + vector similarity with weak-match cutoff."""
    if not clauses:
        return []

    if category_hint == "unknown":
        strict_tokens = _tokenize(query_text)
        has_strong_hit = any(_fts_score(strict_tokens, c) >= 4.0 for c in clauses)
        if not has_strong_hit:
            return []

    query_tokens = _tokenize(query_text)
    if category_hint and category_hint != "unknown":
        query_tokens.extend(_tokenize(category_hint.replace("_", " ")))
    q_vec = Counter(query_tokens)

    fts_scored: list[tuple[str, float]] = []
    vec_scored: list[tuple[str, float]] = []
    raw_hits: dict[str, tuple[float, float]] = {}

    for c in clauses:
        cid = c["clause_code"]
        raw_fts = _fts_score(query_tokens, c)
        c_text = f"{c.get('title', '')} {' '.join(c.get('keywords', []))} {c.get('text', '')}"
        raw_vec = _cosine_counter(q_vec, Counter(_tokenize(c_text)))
        raw_hits[cid] = (raw_fts, raw_vec)

        fts = raw_fts
        vec = raw_vec
        if category_hint and c.get("category") == category_hint:
            fts += 4.5
            vec += 0.25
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
        raw_fts, raw_vec = raw_hits.get(cid, (0.0, 0.0))
        cat_exact = bool(category_hint and clause_map[cid].get("category") == category_hint)
        prop_boost = bool(
            room_exceeded and category_hint == "professional_fee" and clause_map[cid].get("rule_type") == "proportionate"
        )
        # Weak-match guard: require meaningful lexical/cosine evidence unless category explicitly matches
        if not cat_exact and not prop_boost and raw_fts < min_raw_fts and raw_vec < min_raw_vec:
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
    """Match the best policy clauses for every line item in a bill.

    Deterministic rules run FIRST:
    - Exclusion terms (gloves/PPE/syringes/cotton/gauze/kits/registration/documentation)
      always match the exclusion clause (CL-5.1) before retrieval.
    - Medical devices (catheter/guidewire/balloon) match CL-2.2 / CL-3.3.
    - CL-7.1 (modern/robotic) is never returned unless an explicit trigger is present.
    """
    normalized_items = [apply_deterministic_rules(i) for i in bill_items]
    room_cap = float(policy_limits.get("room_rent_daily_cap") or 0)
    inferred_rate = daily_room_rate
    if inferred_rate is None:
        for item in normalized_items:
            if item.get("category") == "room_rent":
                inferred_rate = float(item.get("unit_price") or 0)
                break
    room_exceeded = (
        bool(policy_limits.get("proportionate_deduction_applies", True))
        and room_cap > 0
        and inferred_rate is not None
        and inferred_rate > room_cap
    )

    excl_clause = next((c for c in clauses if c.get("rule_type") == "exclusion"), None)
    exempt_clause = next((c for c in clauses if c.get("rule_type") == "fixed_exempt"), None)
    med_clause = next((c for c in clauses if c.get("category") == "medicines_diagnostics"), None)

    out: dict[str, list[dict[str, Any]]] = {}
    for item in normalized_items:
        item_id = str(item["id"])
        desc = str(item.get("description", ""))
        cat = str(item.get("category") or "unknown").lower()

        if is_exclusion_term(desc) and excl_clause:
            out[item_id] = [{**excl_clause, "match_type": "fts", "relevance_score": 1.0}]
            continue

        if cat == "device":
            device_hits: list[dict[str, Any]] = []
            if exempt_clause:
                device_hits.append({**exempt_clause, "match_type": "fts", "relevance_score": 1.0})
            if med_clause:
                device_hits.append({**med_clause, "match_type": "fts", "relevance_score": 0.9})
            out[item_id] = device_hits
            continue

        if cat == "gst":
            out[item_id] = []
            continue

        # Never allow non-modern items to match CL-7.1 via retrieval keywords
        search_pool = (
            clauses
            if (cat == "modern_treatment" or is_explicit_modern_trigger(desc))
            else [c for c in clauses if c.get("rule_type") != "needs_checking"]
        )
        room_linked = bool(item.get("room_linked", False))
        hits = hybrid_search_clauses(
            query_text=desc,
            clauses=search_pool,
            category_hint=cat,
            room_exceeded=(room_exceeded and room_linked),
            top_k=3,
        )
        out[item_id] = hits
    return out
