"""Direct cited legal research Q&A endpoint powered by the bounded Hybrid RAG orchestrator."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import uuid

# pyrefly: ignore[missing-import]
from fastapi import APIRouter, Request
# pyrefly: ignore[missing-import]
from pydantic import BaseModel, Field, field_validator

from app.agents.orchestrator import run_research
from app.core.config import get_settings
from app.core.logging import request_id_var
from app.db.database import get_connection
from app.security.rate_limit import client_key, research_limiter

router = APIRouter(prefix="/api/research", tags=["research"])


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1500, description="Legal research question.")
    top_k: int = Field(default=8, ge=1, le=20)

    @field_validator("question")
    @classmethod
    def _strip_and_validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Question must contain at least 3 non-whitespace characters.")
        return cleaned


@router.post("/ask")
def ask_question(payload: AskRequest, request: Request) -> dict[str, object]:
    research_limiter.check(client_key(request, "public_ask"))
    settings = get_settings()
    req_id = request_id_var.get()

    with get_connection(settings.db_path) as conn:
        outcome = run_research(
            conn=conn,
            settings=settings,
            question=payload.question,
            request_id=req_id,
            top_k=payload.top_k,
        )
        now = datetime.now(timezone.utc).isoformat()
        for rec in outcome.tool_logs:
            conn.execute(
                """
                INSERT INTO tool_logs (id, message_id, request_id, tool_name, args_json, result_summary, duration_ms, status, created_at)
                VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"tl_{uuid.uuid4().hex[:12]}",
                    req_id,
                    rec.tool_name,
                    rec.args_json,
                    rec.result_summary,
                    rec.duration_ms,
                    rec.status,
                    now,
                ),
            )
        conn.execute(
            """
            INSERT INTO audit_logs (
                id, request_id, user_id, action, resource, status, provider, latency_ms, tokens_in, tokens_out, created_at
            )
            VALUES (?, ?, NULL, 'research_ask', 'corpus', ?, ?, ?, ?, ?, ?)
            """,
            (
                f"aud_{uuid.uuid4().hex[:12]}",
                req_id,
                outcome.status,
                outcome.mode_used,
                outcome.latency_ms,
                outcome.tokens_in,
                outcome.tokens_out,
                now,
            ),
        )

    return {
        "request_id": outcome.request_id,
        "question": outcome.question,
        "answer": outcome.answer,
        "status": outcome.status,
        "refusal_reason": outcome.refusal_reason,
        "mode_used": outcome.mode_used,
        "model_name": outcome.model_name,
        "external_llm_used": outcome.external_llm_used,
        "latency_ms": outcome.latency_ms,
        "citations": [asdict(c) for c in outcome.citations],
        "retrieval_diagnostics": outcome.retrieval_diagnostics,
        "tool_logs": [asdict(tl) for tl in outcome.tool_logs],
    }
