"""Authenticated PDF and HTML upload pipeline with validation, deduplication, versioning, and indexing."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Literal

# pyrefly: ignore[missing-import]
from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from app.core.config import get_settings
from app.core.errors import ValidationError
from app.db.database import get_connection
from app.ingestion.pipeline import IngestSpec, ingest_document
from app.ingestion.validators import validate_upload
from app.retrieval.hybrid import get_embedder
from app.retrieval.vector_store import VectorStore
from app.security.auth import AuthUser, require_csrf
from app.security.rate_limit import client_key, upload_limiter

router = APIRouter(prefix="/api/documents", tags=["uploads"])


def _safe_short_code(raw: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9_]+", "_", raw.strip().upper()).strip("_")
    if len(cleaned) < 2:
        raise ValidationError("short_code must contain at least 2 alphanumeric characters.")
    return cleaned[:48]


@router.post("/upload", status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(..., min_length=3, max_length=200),
    short_code: str = Form(..., min_length=2, max_length=48),
    doc_type: Literal["act", "rules", "amendment", "notification", "uploaded"] = Form("uploaded"),
    version_label: str = Form("Uploaded Version", min_length=1, max_length=120),
    issuer: str = Form("User Upload", min_length=1, max_length=160),
    source_url: str | None = Form(default=None),
    publication_date: str | None = Form(default=None),
    effective_date: str | None = Form(default=None),
    applicability_status: Literal[
        "ENACTED_COMMENCED",
        "PARTIALLY_COMMENCED",
        "ENACTED_PENDING_COMMENCEMENT",
        "SUPERSEDED",
        "DRAFT",
        "UNVERIFIED_UPLOAD",
    ] = Form("UNVERIFIED_UPLOAD"),
    amendment_notes: str | None = Form(default=None),
    user: AuthUser = Depends(require_csrf),
) -> dict[str, object]:
    upload_limiter.check(client_key(request, f"upload:{user.id}"))
    settings = get_settings()
    data = await file.read()
    safe_name, detected_mime = validate_upload(file.filename or "upload.pdf", data, max_mb=settings.max_upload_mb)
    code = _safe_short_code(short_code)

    # Reject non-http(s) source URLs
    clean_url = None
    if source_url and source_url.strip():
        u = source_url.strip()
        if not u.startswith(("https://", "http://")):
            raise ValidationError("source_url must start with https:// or http://.")
        clean_url = u[:500]

    with tempfile.TemporaryDirectory() as td:
        tmp_path = Path(td) / safe_name
        tmp_path.write_bytes(data)

        spec = IngestSpec(
            short_code=code,
            title=title.strip(),
            doc_type=doc_type,
            issuer=issuer.strip(),
            version_label=version_label.strip(),
            applicability_status=applicability_status,
            file_path=tmp_path,
            source_url=clean_url,
            publication_date=(publication_date or "").strip() or None,
            effective_date=(effective_date or "").strip() or None,
            amendment_notes=(amendment_notes or "").strip() or None,
            file_mime=detected_mime,
            uploaded_by=user.id,
            copy_into_dir=settings.upload_path,
        )

        with get_connection(settings.db_path) as conn:
            res = ingest_document(conn, spec)

            # Incrementally embed new chunks if vector store is active
            embedded_count = 0
            if settings.embedding_enabled:
                store = VectorStore(settings.vector_path)
                if store.is_ready():
                    try:
                        embedder = get_embedder(
                            settings.embedding_model, settings.resolve_path(settings.embedding_cache_dir)
                        )
                        embedded_count = store.append_for_version(conn, res.doc_version_id, embedder)
                    except Exception:
                        res.warnings.append("Document indexed for FTS5 keyword search; vector embedding update skipped.")

    return {
        "document_id": res.document_id,
        "doc_version_id": res.doc_version_id,
        "short_code": code,
        "sha256_hash": res.sha256_hash,
        "page_count": res.page_count,
        "section_count": res.section_count,
        "chunk_count": res.chunk_count,
        "cross_ref_count": res.cross_ref_count,
        "embedded_chunks": embedded_count,
        "parse_status": res.parse_status,
        "warnings": res.warnings,
    }
