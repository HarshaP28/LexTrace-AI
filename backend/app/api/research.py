"""Day 1 cited legal research Q&A endpoint (explicit ref + FTS5 + extractive + deterministic verifier)."""

from __future__ import annotations

import time
import uuid
from dataclasses import asdict
from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.logging import request_id_var
from app.db.database import get_connection
from app.llm.extractive import answer_extractive
from app.retrieval.fts_store import retrieve_day1
from app.verification.citation_verifier import verify_citations

router = APIRouter(prefix="/api/research", tags=["research"])


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1500, description="Legal research question.")
    top_k: int = Field(default=8, ge=1, le=20)


@router.post("/ask")
def ask_question(payload: AskRequest) -> dict[str, object]:
    settings = get_settings()
    start = time.perf_counter()
    req_id = request_id_var.get()

    question = payload.question.strip()
    with get_connection(settings.db_path) as conn:
        retrieved, diagnostics = retrieve_day1(conn, question, top_k=payload.top_k)
        retrieved_ids = {r.section_id for r in retrieved}

        answer_text, status, refusal_reason, candidate_cites = answer_extractive(
            query=question,
            retrieved=retrieved,
            diagnostics=diagnostics,
        )
        verified_cites = verify_citations(conn, candidate_cites, retrieved_ids)
        latency_ms = int((time.perf_counter() - start) * 1000)

        # Privacy-safe operational audit log (no raw legal query stored in audit table)
        conn.execute(
            """
            INSERT INTO audit_logs (
                id, request_id, user_id, action, resource, status, provider, latency_ms, tokens_in, tokens_out, created_at
            )
            VALUES (?, ?, NULL, 'research_ask', 'corpus', ?, 'extractive', ?, 0, 0, ?)
            """,
            (
                f"aud_{uuid.uuid4().hex[:12]}",
                req_id,
                status,
                latency_ms,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    return {
        "request_id": req_id,
        "question": question,
        "answer": answer_text,
        "status": status,
        "refusal_reason": refusal_reason,
        "mode_used": "extractive",
        "model_name": None,
        "external_llm_used": False,
        "latency_ms": latency_ms,
        "citations": [asdict(c) for c in verified_cites],
        "retrieval_diagnostics": diagnostics,
    }
