"""Read-only library & section endpoints for Day 1 (uploads & versioning arrive Day 3)."""

from __future__ import annotations

import json

from dataclasses import asdict
# pyrefly: ignore[missing-import]
from fastapi import APIRouter, Query

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.db.database import get_connection
from app.retrieval.fts_store import get_cross_references
from app.retrieval.hybrid import get_embedder, hybrid_retrieve
from app.retrieval.vector_store import VectorStore

router = APIRouter(prefix="/api", tags=["corpus"])


@router.get("/sections/search")
def search_sections(
    q: str = Query(..., min_length=2, max_length=300),
    top_k: int = Query(default=12, ge=1, le=30),
) -> dict[str, object]:
    settings = get_settings()
    store = VectorStore(settings.vector_path)
    embedder = (
        get_embedder(settings.embedding_model, settings.resolve_path(settings.embedding_cache_dir))
        if settings.embedding_enabled
        else None
    )
    with get_connection(settings.db_path) as conn:
        hits, diagnostics = hybrid_retrieve(
            conn=conn,
            query=q.strip(),
            top_k=top_k,
            rrf_k=settings.rrf_k,
            vector_store=store if store.is_ready() else None,
            embedder=embedder,
        )
    return {
        "query": q.strip(),
        "diagnostics": diagnostics,
        "results": [asdict(h) for h in hits],
    }


@router.get("/documents")
def list_documents() -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        rows = conn.execute(
            """
            SELECT d.id AS document_id, d.short_code, d.title, d.doc_type, d.jurisdiction, d.issuer,
                   v.id AS doc_version_id, v.version_label, v.source_url, v.publication_date,
                   v.effective_date, v.applicability_status, v.amendment_notes, v.file_name,
                   v.file_mime, v.file_size_bytes, v.sha256_hash, v.page_count,
                   v.parse_status, v.parse_warnings_json,
                   (SELECT COUNT(*) FROM sections s WHERE s.doc_version_id = v.id AND s.node_type IN ('section','rule')) AS unit_count,
                   (SELECT COUNT(*) FROM chunks c WHERE c.doc_version_id = v.id) AS chunk_count
            FROM documents d
            JOIN document_versions v ON v.document_id = d.id AND v.is_current = 1
            ORDER BY v.publication_date ASC
            """
        ).fetchall()

    items = []
    for r in rows:
        item = dict(r)
        item["parse_warnings"] = json.loads(item.pop("parse_warnings_json") or "[]")
        items.append(item)
    return {"documents": items}


@router.get("/documents/{doc_version_id}/sections")
def list_document_sections(doc_version_id: str) -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        ver = conn.execute(
            """
            SELECT v.id, v.version_label, v.applicability_status, v.source_url,
                   d.short_code, d.title
            FROM document_versions v
            JOIN documents d ON d.id = v.document_id
            WHERE v.id = ?
            """,
            (doc_version_id,),
        ).fetchone()
        if not ver:
            raise NotFoundError("Document version not found.")

        rows = conn.execute(
            """
            SELECT id, parent_id, node_type, label, canonical_ref, title,
                   page_start, page_end, sort_order, applicability_status, effective_date
            FROM sections
            WHERE doc_version_id = ?
            ORDER BY sort_order ASC
            """,
            (doc_version_id,),
        ).fetchall()

    return {
        "document": dict(ver),
        "sections": [dict(r) for r in rows],
    }


@router.get("/sections/{section_id}")
def get_section_detail(section_id: str) -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        row = conn.execute(
            """
            SELECT s.*, d.short_code, d.title AS doc_title, d.issuer,
                   v.version_label, v.source_url, v.publication_date, v.sha256_hash, v.amendment_notes
            FROM sections s
            JOIN document_versions v ON v.id = s.doc_version_id
            JOIN documents d ON d.id = v.document_id
            WHERE s.id = ?
            """,
            (section_id,),
        ).fetchone()
        if not row:
            raise NotFoundError("Section not found.")
        xrefs = get_cross_references(conn, section_id, limit=20)
    data = dict(row)
    data["cross_references"] = xrefs
    return data
