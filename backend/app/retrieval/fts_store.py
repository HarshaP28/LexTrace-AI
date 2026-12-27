"""SQLite FTS5 BM25 keyword retrieval, explicit reference lookup, and cross-reference helpers."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass

from app.retrieval.ref_parser import parse_explicit_refs

_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being", "to", "of", "in",
    "on", "for", "with", "at", "by", "from", "as", "into", "about", "what", "which", "who",
    "whom", "whose", "where", "when", "why", "how", "does", "do", "did", "can", "could",
    "should", "would", "shall", "may", "under", "india", "indian", "law", "provision",
    "provisions", "explain", "tell", "me", "give", "and", "or", "if", "that", "this", "it",
    "its", "their", "there", "has", "have", "had", "say", "says", "state", "states",
}


@dataclass
class RetrievedSection:
    section_id: str
    doc_version_id: str
    short_code: str
    doc_title: str
    version_label: str
    source_url: str | None
    publication_date: str | None
    canonical_ref: str
    node_type: str
    title: str
    text: str
    page_start: int | None
    page_end: int | None
    applicability_status: str
    effective_date: str | None
    score: float
    match_source: str  # explicit_ref | fts5_bm25 | semantic | hybrid | cross_ref


def _row_to_retrieved(row: sqlite3.Row, score: float, match_source: str) -> RetrievedSection:
    return RetrievedSection(
        section_id=row["id"],
        doc_version_id=row["doc_version_id"],
        short_code=row["short_code"],
        doc_title=row["doc_title"],
        version_label=row["version_label"],
        source_url=row["source_url"],
        publication_date=row["publication_date"],
        canonical_ref=row["canonical_ref"],
        node_type=row["node_type"],
        title=row["title"],
        text=row["text"],
        page_start=row["page_start"],
        page_end=row["page_end"],
        applicability_status=row["applicability_status"],
        effective_date=row["effective_date"],
        score=score,
        match_source=match_source,
    )


def _tokenize_fts_query(query: str) -> str:
    """Build a safe FTS5 OR-query (prevents FTS5 syntax injection from user quotes/operators)."""
    tokens = re.findall(r"[A-Za-z0-9]{2,}", query.lower())
    filtered = [t for t in tokens if t not in _STOPWORDS]
    if not filtered:
        filtered = tokens[:6]
    if not filtered:
        return ""
    # Quote every token so FTS5 operators (AND, OR, NOT, NEAR, -) are treated as literals
    unique = list(dict.fromkeys(filtered))[:12]
    return " OR ".join(f'"{t}"' for t in unique)


def lookup_exact_refs(
    conn: sqlite3.Connection,
    canonical_refs: list[str],
    doc_hints: list[str] | None = None,
) -> list[RetrievedSection]:
    if not canonical_refs:
        return []
    placeholders = ",".join("?" for _ in canonical_refs)
    params: list[str] = [r.lower() for r in canonical_refs]
    sql = f"""
        SELECT s.*, d.short_code, d.title AS doc_title, v.version_label, v.source_url, v.publication_date
        FROM sections s
        JOIN document_versions v ON v.id = s.doc_version_id AND v.is_current = 1
        JOIN documents d ON d.id = v.document_id
        WHERE LOWER(s.canonical_ref) IN ({placeholders})
    """
    if doc_hints:
        d_ph = ",".join("?" for _ in doc_hints)
        sql += f" AND d.short_code IN ({d_ph})"
        params.extend(doc_hints)
    sql += " ORDER BY s.sort_order ASC"
    rows = conn.execute(sql, params).fetchall()
    return [_row_to_retrieved(r, score=10.0, match_source="explicit_ref") for r in rows]


def search_fts(
    conn: sqlite3.Connection,
    query: str,
    top_k: int = 8,
    doc_hints: list[str] | None = None,
) -> list[RetrievedSection]:
    fts_expr = _tokenize_fts_query(query)
    if not fts_expr:
        return []
    params: list[object] = [fts_expr]
    doc_filter = ""
    if doc_hints:
        d_ph = ",".join("?" for _ in doc_hints)
        doc_filter = f" AND d.short_code IN ({d_ph})"
        params.extend(doc_hints)
    params.append(top_k)

    # BM25 in SQLite FTS5 returns negative values (more negative = better match)
    sql = f"""
        SELECT s.*, d.short_code, d.title AS doc_title, v.version_label, v.source_url, v.publication_date,
               bm25(sections_fts, 0.0, 0.0, 2.0, 1.5, 5.0, 4.0, 1.0) AS rank_score
        FROM sections_fts
        JOIN sections s ON s.id = sections_fts.section_id
        JOIN document_versions v ON v.id = s.doc_version_id AND v.is_current = 1
        JOIN documents d ON d.id = v.document_id
        WHERE sections_fts MATCH ?
          AND s.node_type IN ('section', 'rule', 'document_body', 'preamble', 'schedule')
          {doc_filter}
        ORDER BY rank_score ASC
        LIMIT ?
    """
    rows = conn.execute(sql, params).fetchall()
    return [_row_to_retrieved(r, score=max(0.0, -float(r["rank_score"])), match_source="fts5_bm25") for r in rows]


def get_section_by_id(conn: sqlite3.Connection, section_id: str) -> RetrievedSection | None:
    row = conn.execute(
        """
        SELECT s.*, d.short_code, d.title AS doc_title, v.version_label, v.source_url, v.publication_date
        FROM sections s
        JOIN document_versions v ON v.id = s.doc_version_id
        JOIN documents d ON d.id = v.document_id
        WHERE s.id = ?
        """,
        (section_id,),
    ).fetchone()
    if not row:
        return None
    return _row_to_retrieved(row, score=1.0, match_source="explicit_ref")


def get_cross_references(conn: sqlite3.Connection, section_id: str, limit: int = 5) -> list[dict[str, str | None]]:
    rows = conn.execute(
        """
        SELECT xr.target_ref, xr.raw_mention, xr.target_section_id,
               s.title AS target_title, s.canonical_ref AS target_canonical, d.short_code AS target_doc_code
        FROM cross_references xr
        LEFT JOIN sections s ON s.id = xr.target_section_id
        LEFT JOIN document_versions v ON v.id = s.doc_version_id
        LEFT JOIN documents d ON d.id = v.document_id
        WHERE xr.source_section_id = ?
        LIMIT ?
        """,
        (section_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def retrieve_day1(conn: sqlite3.Connection, query: str, top_k: int = 8) -> tuple[list[RetrievedSection], dict[str, object]]:
    """Day 1 retrieval: explicit section/rule lookup + FTS5 BM25 keyword search (hybrid ONNX arrives Day 2)."""
    refs = parse_explicit_refs(query)
    explicit_targets = refs.section_refs + refs.rule_refs

    results: list[RetrievedSection] = []
    seen: set[str] = set()

    if explicit_targets:
        exact_hits = lookup_exact_refs(conn, explicit_targets, refs.doc_hints or None)
        # If doc_hint was too restrictive and yielded nothing, retry across all docs
        if not exact_hits and refs.doc_hints:
            exact_hits = lookup_exact_refs(conn, explicit_targets, None)
        for h in exact_hits:
            if h.section_id not in seen:
                seen.add(h.section_id)
                results.append(h)

    fts_hits = search_fts(conn, query, top_k=top_k, doc_hints=refs.doc_hints or None)
    if len(fts_hits) < 3 and refs.doc_hints:
        # Broaden if hint filtered too aggressively
        fts_hits.extend(search_fts(conn, query, top_k=top_k, doc_hints=None))

    for h in fts_hits:
        if h.section_id not in seen:
            seen.add(h.section_id)
            results.append(h)

    diagnostics = {
        "explicit_section_refs": refs.section_refs,
        "explicit_rule_refs": refs.rule_refs,
        "doc_hints": refs.doc_hints,
        "explicit_found_count": sum(1 for r in results if r.match_source == "explicit_ref"),
        "fts_count": sum(1 for r in results if r.match_source == "fts5_bm25"),
        "retrieval_mode": "explicit_ref+fts5_bm25",
    }
    return results[:top_k], diagnostics
