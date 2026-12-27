"""System status, model settings (secrets redacted), vector index control, and privacy-safe audit/latency logs."""

from __future__ import annotations

# pyrefly: ignore[missing-import]
from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.db.database import get_connection, health_check
from app.llm.providers import build_llm_provider
from app.retrieval.hybrid import get_embedder
from app.retrieval.vector_store import VectorStore
from app.security.auth import AuthUser, get_current_user, require_csrf

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/status")
def system_status() -> dict[str, object]:
    settings = get_settings()
    db_ok, db_msg = health_check(settings.db_path)
    store = VectorStore(settings.vector_path)
    provider = build_llm_provider(settings)
    if provider is not None:
        llm_ok, llm_msg = provider.is_available()
        model_name = provider.model_name
        external = provider.is_external
    else:
        llm_ok = False
        llm_msg = "No external LLM configured — running offline Extractive Research Mode."
        model_name = None
        external = False

    return {
        "environment": settings.app_env,
        "database": {"ok": db_ok, "detail": db_msg},
        "embeddings": {
            "enabled": settings.embedding_enabled,
            "model": settings.embedding_model,
            "index_ready": store.is_ready(),
            "indexed_chunks": store.count(),
        },
        "llm": {
            "configured_provider": settings.llm_provider,
            "active_model": model_name,
            "available": llm_ok,
            "detail": llm_msg,
            "external_provider": external,
            "disclosure": (
                "Questions and retrieved statutory excerpts are sent to an external LLM API when configured."
                if external
                else "All research queries stay on this machine (offline Extractive Mode or local Ollama)."
            ),
        },
        "agent_limits": {
            "max_iterations": settings.agent_max_iterations,
            "timeout_seconds": settings.agent_timeout_seconds,
            "retrieval_top_k": settings.retrieval_top_k,
            "rrf_k": settings.rrf_k,
        },
    }


@router.post("/embeddings/rebuild")
def rebuild_embeddings(_user: AuthUser = Depends(require_csrf)) -> dict[str, object]:
    settings = get_settings()
    embedder = get_embedder(settings.embedding_model, settings.resolve_path(settings.embedding_cache_dir))
    store = VectorStore(settings.vector_path)
    with get_connection(settings.db_path) as conn:
        count = store.rebuild(conn, embedder)
    return {"status": "rebuilt", "model": settings.embedding_model, "indexed_chunks": count}


@router.get("/logs")
def get_usage_logs(_user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        audit = conn.execute(
            """
            SELECT id, request_id, action, status, provider, latency_ms, tokens_in, tokens_out, created_at
            FROM audit_logs
            ORDER BY created_at DESC
            LIMIT 100
            """
        ).fetchall()
        tools = conn.execute(
            """
            SELECT id, request_id, tool_name, result_summary, duration_ms, status, created_at
            FROM tool_logs
            ORDER BY created_at DESC
            LIMIT 100
            """
        ).fetchall()
        stats = conn.execute(
            """
            SELECT COUNT(*) AS total_requests,
                   AVG(latency_ms) AS avg_latency_ms,
                   MAX(latency_ms) AS max_latency_ms,
                   SUM(CASE WHEN status = 'refused' THEN 1 ELSE 0 END) AS refused_count,
                   SUM(COALESCE(tokens_in, 0)) AS total_tokens_in,
                   SUM(COALESCE(tokens_out, 0)) AS total_tokens_out
            FROM audit_logs
            """
        ).fetchone()
    return {
        "summary": {
            "total_requests": stats["total_requests"] or 0,
            "avg_latency_ms": round(float(stats["avg_latency_ms"] or 0.0), 1),
            "max_latency_ms": stats["max_latency_ms"] or 0,
            "refused_count": stats["refused_count"] or 0,
            "total_tokens_in": stats["total_tokens_in"] or 0,
            "total_tokens_out": stats["total_tokens_out"] or 0,
        },
        "audit_logs": [dict(r) for r in audit],
        "tool_logs": [dict(r) for r in tools],
    }
