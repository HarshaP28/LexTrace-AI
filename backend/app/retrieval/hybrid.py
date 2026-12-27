"""Hybrid RAG Retriever: Explicit Ref + SQLite FTS5 (BM25) + Local ONNX BGE Embeddings + RRF Fusion
+ lightweight cross-reference & parent-section expansion.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from app.retrieval.embeddings import EmbeddingService
from app.retrieval.fts_store import (
    RetrievedSection,
    _row_to_retrieved,
    get_cross_references,
    get_section_by_id,
    lookup_exact_refs,
    search_fts,
)
from app.retrieval.ref_parser import parse_explicit_refs
from app.retrieval.vector_store import VectorStore

logger = logging.getLogger("lextrace.hybrid")

_SHARED_EMBEDDER: EmbeddingService | None = None


def get_embedder(model_name: str, cache_dir: Path) -> EmbeddingService:
    global _SHARED_EMBEDDER
    if _SHARED_EMBEDDER is None or _SHARED_EMBEDDER.model_name != model_name:
        _SHARED_EMBEDDER = EmbeddingService(model_name=model_name, cache_dir=cache_dir)
    return _SHARED_EMBEDDER


def _chunks_to_sections(
    conn: sqlite3.Connection,
    chunk_hits: list[tuple[str, float]],
    doc_hints: list[str] | None = None,
) -> list[RetrievedSection]:
    if not chunk_hits:
        return []
    score_map = dict(chunk_hits)
    placeholders = ",".join("?" for _ in chunk_hits)
    params: list[object] = [cid for cid, _ in chunk_hits]
    doc_filter = ""
    if doc_hints:
        d_ph = ",".join("?" for _ in doc_hints)
        doc_filter = f" AND d.short_code IN ({d_ph})"
        params.extend(doc_hints)

    rows = conn.execute(
        f"""
        SELECT c.id AS chunk_id, s.*, d.short_code, d.title AS doc_title,
               v.version_label, v.source_url, v.publication_date
        FROM chunks c
        JOIN sections s ON s.id = c.section_id
        JOIN document_versions v ON v.id = s.doc_version_id AND v.is_current = 1
        JOIN documents d ON d.id = v.document_id
        WHERE c.id IN ({placeholders})
          AND s.node_type IN ('section', 'rule', 'document_body', 'preamble', 'schedule')
          {doc_filter}
        """,
        params,
    ).fetchall()

    best_by_section: dict[str, RetrievedSection] = {}
    for r in rows:
        sim = score_map.get(r["chunk_id"], 0.0)
        sid = r["id"]
        if sid not in best_by_section or sim > best_by_section[sid].score:
            best_by_section[sid] = _row_to_retrieved(r, score=sim, match_source="semantic")
    return sorted(best_by_section.values(), key=lambda x: x.score, reverse=True)


def reciprocal_rank_fusion(
    ranked_lists: list[tuple[list[RetrievedSection], float]],
    rrf_k: int = 60,
) -> list[RetrievedSection]:
    """Scale-invariant RRF fusion across explicit, lexical (BM25), and semantic rankings."""
    fused_scores: dict[str, float] = {}
    best_obj: dict[str, RetrievedSection] = {}
    sources: dict[str, set[str]] = {}

    for items, weight in ranked_lists:
        for rank, item in enumerate(items, start=1):
            sid = item.section_id
            fused_scores[sid] = fused_scores.get(sid, 0.0) + weight * (1.0 / (rrf_k + rank))
            if sid not in best_obj:
                best_obj[sid] = item
                sources[sid] = {item.match_source}
            else:
                sources[sid].add(item.match_source)

    merged: list[RetrievedSection] = []
    for sid, score in sorted(fused_scores.items(), key=lambda kv: kv[1], reverse=True):
        sec = best_obj[sid]
        src_set = sources[sid]
        if "explicit_ref" in src_set:
            label = "explicit_ref"
        elif len(src_set) > 1:
            label = "hybrid"
        else:
            label = next(iter(src_set))
        merged.append(
            RetrievedSection(
                section_id=sec.section_id,
                doc_version_id=sec.doc_version_id,
                short_code=sec.short_code,
                doc_title=sec.doc_title,
                version_label=sec.version_label,
                source_url=sec.source_url,
                publication_date=sec.publication_date,
                canonical_ref=sec.canonical_ref,
                node_type=sec.node_type,
                title=sec.title,
                text=sec.text,
                page_start=sec.page_start,
                page_end=sec.page_end,
                applicability_status=sec.applicability_status,
                effective_date=sec.effective_date,
                score=score,
                match_source=label,
            )
        )
    return merged


def hybrid_retrieve(
    conn: sqlite3.Connection,
    query: str,
    top_k: int = 8,
    rrf_k: int = 60,
    vector_store: VectorStore | None = None,
    embedder: EmbeddingService | None = None,
    expand_cross_refs: bool = True,
) -> tuple[list[RetrievedSection], dict[str, object]]:
    """Run complete hybrid RAG retrieval with honest diagnostics."""
    refs = parse_explicit_refs(query)
    explicit_targets = refs.section_refs + refs.rule_refs

    explicit_hits: list[RetrievedSection] = []
    if explicit_targets:
        explicit_hits = lookup_exact_refs(conn, explicit_targets, refs.doc_hints or None)
        if not explicit_hits and refs.doc_hints:
            explicit_hits = lookup_exact_refs(conn, explicit_targets, None)

    fts_hits = search_fts(conn, query, top_k=max(12, top_k * 2), doc_hints=refs.doc_hints or None)
    if len(fts_hits) < 4 and refs.doc_hints:
        seen_fts = {h.section_id for h in fts_hits}
        for h in search_fts(conn, query, top_k=max(12, top_k * 2), doc_hints=None):
            if h.section_id not in seen_fts:
                fts_hits.append(h)

    sem_hits: list[RetrievedSection] = []
    semantic_used = False
    semantic_error: str | None = None
    if vector_store is not None and embedder is not None and vector_store.is_ready():
        try:
            q_vec = embedder.embed_query(query)
            raw_chunk_hits = vector_store.search(q_vec, top_k=max(18, top_k * 3))
            sem_hits = _chunks_to_sections(conn, raw_chunk_hits, refs.doc_hints or None)
            if len(sem_hits) < 4 and refs.doc_hints:
                seen_s = {s.section_id for s in sem_hits}
                for s in _chunks_to_sections(conn, raw_chunk_hits, None):
                    if s.section_id not in seen_s:
                        sem_hits.append(s)
            semantic_used = True
        except Exception as exc:
            semantic_error = str(exc)
            logger.warning("Semantic retrieval unavailable; falling back to BM25", extra={"extra_fields": {"error": semantic_error}})

    # Combine with RRF (explicit matches receive highest weight)
    ranked_lists: list[tuple[list[RetrievedSection], float]] = []
    if explicit_hits:
        ranked_lists.append((explicit_hits, 3.0))
    if fts_hits:
        ranked_lists.append((fts_hits, 1.2))
    if sem_hits:
        ranked_lists.append((sem_hits, 1.35))

    fused = reciprocal_rank_fusion(ranked_lists, rrf_k=rrf_k)

    # Ensure explicit matches always remain pinned at top
    top_results = fused[:top_k]
    top_ids = {r.section_id for r in top_results}

    # Expand up to 2 direct statutory cross-references for top 2 hits when room exists
    xref_added = 0
    if expand_cross_refs and top_results and len(top_results) < top_k:
        for base in top_results[:2]:
            for xr in get_cross_references(conn, base.section_id, limit=2):
                tid = xr.get("target_section_id")
                if tid and tid not in top_ids and len(top_results) < top_k:
                    tsec = get_section_by_id(conn, tid)
                    if tsec:
                        tsec.match_source = "cross_ref"
                        tsec.score = 0.005
                        top_results.append(tsec)
                        top_ids.add(tid)
                        xref_added += 1
                        if xref_added >= 2:
                            break
            if xref_added >= 2:
                break

    best_bm25 = max((h.score for h in fts_hits), default=0.0)
    best_sem = max((h.score for h in sem_hits), default=0.0)

    mode = "explicit_ref+fts5+bge_onnx_rrf" if semantic_used else "explicit_ref+fts5_bm25"
    diagnostics: dict[str, object] = {
        "explicit_section_refs": refs.section_refs,
        "explicit_rule_refs": refs.rule_refs,
        "doc_hints": refs.doc_hints,
        "explicit_found_count": len(explicit_hits),
        "fts_count": len(fts_hits),
        "semantic_count": len(sem_hits),
        "semantic_used": semantic_used,
        "semantic_error": semantic_error,
        "xref_expanded_count": xref_added,
        "best_bm25_score": round(best_bm25, 3),
        "best_semantic_score": round(best_sem, 3),
        "retrieval_mode": mode,
    }
    return top_results, diagnostics
