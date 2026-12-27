"""Health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.db.database import get_connection, health_check

router = APIRouter(tags=["health"])


@router.get("/api/health")
def health() -> dict[str, object]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": "LexTrace AI",
        "environment": settings.app_env,
        "mode": settings.llm_provider,
        "external_llm_enabled": settings.is_external_llm,
    }


@router.get("/api/ready")
def ready() -> dict[str, object]:
    settings = get_settings()
    db_ok, db_msg = health_check(settings.db_path)
    doc_count = 0
    section_count = 0
    if db_ok:
        with get_connection(settings.db_path) as conn:
            doc_count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            section_count = conn.execute(
                "SELECT COUNT(*) FROM sections WHERE node_type IN ('section','rule')"
            ).fetchone()[0]
    return {
        "ready": db_ok and doc_count > 0,
        "database": {"ok": db_ok, "detail": db_msg},
        "corpus": {"documents": doc_count, "sections_and_rules": section_count},
        "llm_provider": settings.llm_provider,
        "embedding_enabled": settings.embedding_enabled,
    }
