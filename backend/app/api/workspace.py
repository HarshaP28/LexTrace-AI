"""Authenticated Legal Research Workspace API:
Matters, Threads, Follow-ups, Citations, Pinned Sections, Notes, Search, Printable Export, Deletion.
All endpoints enforce strict per-user ownership isolation.
"""

from __future__ import annotations

import html
import uuid
from dataclasses import asdict
from datetime import datetime, timezone

# pyrefly: ignore[missing-import]
from fastapi import APIRouter, Depends, Query, Request
# pyrefly: ignore[missing-import]
from fastapi.responses import HTMLResponse
# pyrefly: ignore[missing-import]
from pydantic import BaseModel, Field, field_validator

from app.agents.orchestrator import run_research
from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.core.logging import request_id_var
from app.db.database import get_connection
from app.security.auth import AuthUser, get_current_user, require_csrf
from app.security.rate_limit import client_key, research_limiter

router = APIRouter(prefix="/api", tags=["workspace"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MatterCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=800)


class MatterUpdate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=800)


class ThreadCreate(BaseModel):
    matter_id: str
    title: str = Field(..., min_length=2, max_length=180)


class ThreadAsk(BaseModel):
    question: str = Field(..., min_length=3, max_length=1500)
    top_k: int = Field(default=8, ge=1, le=20)
    confirm_external_llm: bool = Field(default=False)

    @field_validator("question")
    @classmethod
    def _strip_and_validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Question must contain at least 3 non-whitespace characters.")
        return cleaned


class PinCreate(BaseModel):
    section_id: str
    matter_id: str | None = None
    note: str = Field(default="", max_length=1000)


class PinUpdate(BaseModel):
    note: str = Field(..., max_length=1000)


# ---------------------------------------------------------------------------
# Matters
# ---------------------------------------------------------------------------

@router.get("/matters")
def list_matters(user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        rows = conn.execute(
            """
            SELECT m.*,
                   (SELECT COUNT(*) FROM threads t WHERE t.matter_id = m.id) AS thread_count,
                   (SELECT COUNT(*) FROM pinned_sections p WHERE p.matter_id = m.id AND p.user_id = m.user_id) AS pin_count
            FROM matters m
            WHERE m.user_id = ?
            ORDER BY m.updated_at DESC
            """,
            (user.id,),
        ).fetchall()
    return {"matters": [dict(r) for r in rows]}


@router.post("/matters", status_code=201)
def create_matter(payload: MatterCreate, user: AuthUser = Depends(require_csrf)) -> dict[str, object]:
    settings = get_settings()
    now = _now()
    mid = f"mat_{uuid.uuid4().hex[:12]}"
    with get_connection(settings.db_path) as conn:
        conn.execute(
            "INSERT INTO matters (id, user_id, title, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (mid, user.id, payload.title.strip(), payload.description.strip(), now, now),
        )
    return {"id": mid, "title": payload.title.strip(), "description": payload.description.strip(), "created_at": now, "updated_at": now}


@router.patch("/matters/{matter_id}")
def update_matter(matter_id: str, payload: MatterUpdate, user: AuthUser = Depends(require_csrf)) -> dict[str, object]:
    settings = get_settings()
    now = _now()
    with get_connection(settings.db_path) as conn:
        cur = conn.execute(
            "UPDATE matters SET title = ?, description = ?, updated_at = ? WHERE id = ? AND user_id = ?",
            (payload.title.strip(), payload.description.strip(), now, matter_id, user.id),
        )
        if cur.rowcount == 0:
            raise NotFoundError("Matter not found.")
    return {"id": matter_id, "title": payload.title.strip(), "description": payload.description.strip(), "updated_at": now}


@router.delete("/matters/{matter_id}")
def delete_matter(matter_id: str, user: AuthUser = Depends(require_csrf)) -> dict[str, str]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        cur = conn.execute("DELETE FROM matters WHERE id = ? AND user_id = ?", (matter_id, user.id))
        if cur.rowcount == 0:
            raise NotFoundError("Matter not found.")
    return {"status": "deleted"}


# ---------------------------------------------------------------------------
# Threads & Messages
# ---------------------------------------------------------------------------

@router.get("/matters/{matter_id}/threads")
def list_threads(matter_id: str, user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        m = conn.execute("SELECT id FROM matters WHERE id = ? AND user_id = ?", (matter_id, user.id)).fetchone()
        if not m:
            raise NotFoundError("Matter not found.")
        rows = conn.execute(
            """
            SELECT t.*, (SELECT COUNT(*) FROM messages msg WHERE msg.thread_id = t.id) AS message_count
            FROM threads t
            WHERE t.matter_id = ? AND t.user_id = ?
            ORDER BY t.updated_at DESC
            """,
            (matter_id, user.id),
        ).fetchall()
    return {"threads": [dict(r) for r in rows]}


@router.post("/threads", status_code=201)
def create_thread(payload: ThreadCreate, user: AuthUser = Depends(require_csrf)) -> dict[str, object]:
    settings = get_settings()
    now = _now()
    tid = f"thr_{uuid.uuid4().hex[:12]}"
    with get_connection(settings.db_path) as conn:
        m = conn.execute("SELECT id FROM matters WHERE id = ? AND user_id = ?", (payload.matter_id, user.id)).fetchone()
        if not m:
            raise NotFoundError("Matter not found.")
        conn.execute(
            "INSERT INTO threads (id, matter_id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (tid, payload.matter_id, user.id, payload.title.strip(), now, now),
        )
        conn.execute("UPDATE matters SET updated_at = ? WHERE id = ?", (now, payload.matter_id))
    return {"id": tid, "matter_id": payload.matter_id, "title": payload.title.strip(), "created_at": now, "updated_at": now}


@router.delete("/threads/{thread_id}")
def delete_thread(thread_id: str, user: AuthUser = Depends(require_csrf)) -> dict[str, str]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        cur = conn.execute("DELETE FROM threads WHERE id = ? AND user_id = ?", (thread_id, user.id))
        if cur.rowcount == 0:
            raise NotFoundError("Thread not found.")
    return {"status": "deleted"}


@router.get("/threads/{thread_id}")
def get_thread_detail(thread_id: str, user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        thr = conn.execute(
            """
            SELECT t.*, m.title AS matter_title
            FROM threads t JOIN matters m ON m.id = t.matter_id
            WHERE t.id = ? AND t.user_id = ?
            """,
            (thread_id, user.id),
        ).fetchone()
        if not thr:
            raise NotFoundError("Thread not found.")
        msgs = conn.execute(
            "SELECT * FROM messages WHERE thread_id = ? ORDER BY created_at ASC", (thread_id,)
        ).fetchall()
        messages_out = []
        for msg in msgs:
            d = dict(msg)
            d["external_llm_used"] = bool(d["external_llm_used"])
            cites = conn.execute(
                """
                SELECT c.id, c.section_id, c.claim_text, c.quoted_text, c.verification_status,
                       c.verifier_notes, c.is_endorsed,
                       s.canonical_ref, s.title, s.page_start, s.page_end,
                       s.applicability_status, s.effective_date,
                       doc.short_code, doc.title AS doc_title, v.source_url
                FROM citations c
                JOIN sections s ON s.id = c.section_id
                JOIN document_versions v ON v.id = s.doc_version_id
                JOIN documents doc ON doc.id = v.document_id
                WHERE c.message_id = ?
                """,
                (msg["id"],),
            ).fetchall()
            d["citations"] = [{**dict(c), "is_endorsed": bool(c["is_endorsed"])} for c in cites]
            messages_out.append(d)
    return {"thread": dict(thr), "messages": messages_out}


@router.post("/threads/{thread_id}/ask")
def ask_in_thread(
    thread_id: str,
    payload: ThreadAsk,
    request: Request,
    user: AuthUser = Depends(require_csrf),
) -> dict[str, object]:
    research_limiter.check(client_key(request, f"ask:{user.id}"))
    settings = get_settings()
    req_id = request_id_var.get()
    now = _now()

    with get_connection(settings.db_path) as conn:
        thr = conn.execute(
            "SELECT id, matter_id FROM threads WHERE id = ? AND user_id = ?", (thread_id, user.id)
        ).fetchone()
        if not thr:
            raise NotFoundError("Thread not found.")

        # Build concise prior context for follow-ups
        prev = conn.execute(
            "SELECT role, content FROM messages WHERE thread_id = ? ORDER BY created_at DESC LIMIT 2",
            (thread_id,),
        ).fetchall()
        prior_context = " | ".join(r["content"][:180] for r in reversed(prev)) if prev else ""

        user_msg_id = f"msg_{uuid.uuid4().hex[:12]}"
        conn.execute(
            """
            INSERT INTO messages (id, thread_id, role, content, status, request_id, created_at)
            VALUES (?, ?, 'user', ?, 'ok', ?, ?)
            """,
            (user_msg_id, thread_id, payload.question.strip(), req_id, now),
        )

        outcome = run_research(
            conn=conn,
            settings=settings,
            question=payload.question,
            request_id=req_id,
            top_k=payload.top_k,
            thread_context=prior_context,
        )

        asst_msg_id = f"msg_{uuid.uuid4().hex[:12]}"
        asst_now = _now()
        conn.execute(
            """
            INSERT INTO messages (
                id, thread_id, role, content, status, refusal_reason, mode_used, model_name,
                external_llm_used, latency_ms, request_id, created_at
            )
            VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                asst_msg_id,
                thread_id,
                outcome.answer,
                outcome.status,
                outcome.refusal_reason,
                outcome.mode_used,
                outcome.model_name,
                1 if outcome.external_llm_used else 0,
                outcome.latency_ms,
                req_id,
                asst_now,
            ),
        )

        for c in outcome.citations:
            conn.execute(
                """
                INSERT INTO citations (
                    id, message_id, section_id, claim_text, quoted_text,
                    verification_status, verifier_notes, is_endorsed
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"cit_{uuid.uuid4().hex[:12]}",
                    asst_msg_id,
                    c.section_id,
                    c.claim_text,
                    c.quoted_text,
                    c.verification_status,
                    c.verifier_notes,
                    1 if c.is_endorsed else 0,
                ),
            )

        for rec in outcome.tool_logs:
            conn.execute(
                """
                INSERT INTO tool_logs (id, message_id, request_id, tool_name, args_json, result_summary, duration_ms, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"tl_{uuid.uuid4().hex[:12]}",
                    asst_msg_id,
                    req_id,
                    rec.tool_name,
                    rec.args_json,
                    rec.result_summary,
                    rec.duration_ms,
                    rec.status,
                    asst_now,
                ),
            )

        conn.execute(
            """
            INSERT INTO audit_logs (
                id, request_id, user_id, action, resource, status, provider, latency_ms, tokens_in, tokens_out, created_at
            )
            VALUES (?, ?, ?, 'thread_ask', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"aud_{uuid.uuid4().hex[:12]}",
                req_id,
                user.id,
                thread_id,
                outcome.status,
                outcome.mode_used,
                outcome.latency_ms,
                outcome.tokens_in,
                outcome.tokens_out,
                asst_now,
            ),
        )
        conn.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (asst_now, thread_id))
        conn.execute("UPDATE matters SET updated_at = ? WHERE id = ?", (asst_now, thr["matter_id"]))

    return {
        "message_id": asst_msg_id,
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


# ---------------------------------------------------------------------------
# Pinned Sections & Notes
# ---------------------------------------------------------------------------

@router.get("/pins")
def list_pins(matter_id: str | None = None, user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    settings = get_settings()
    params: list[object] = [user.id]
    filter_sql = ""
    if matter_id:
        filter_sql = " AND p.matter_id = ?"
        params.append(matter_id)
    with get_connection(settings.db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT p.id, p.matter_id, p.section_id, p.note, p.created_at,
                   m.title AS matter_title,
                   s.canonical_ref, s.title, s.text, s.page_start, s.applicability_status, s.effective_date,
                   d.short_code, d.title AS doc_title, v.source_url
            FROM pinned_sections p
            LEFT JOIN matters m ON m.id = p.matter_id
            JOIN sections s ON s.id = p.section_id
            JOIN document_versions v ON v.id = s.doc_version_id
            JOIN documents d ON d.id = v.document_id
            WHERE p.user_id = ? {filter_sql}
            ORDER BY p.created_at DESC
            """,
            params,
        ).fetchall()
    return {"pins": [dict(r) for r in rows]}


@router.post("/pins", status_code=201)
def create_pin(payload: PinCreate, user: AuthUser = Depends(require_csrf)) -> dict[str, object]:
    settings = get_settings()
    now = _now()
    pid = f"pin_{uuid.uuid4().hex[:12]}"
    with get_connection(settings.db_path) as conn:
        sec = conn.execute("SELECT id FROM sections WHERE id = ?", (payload.section_id,)).fetchone()
        if not sec:
            raise NotFoundError("Section not found.")
        if payload.matter_id:
            m = conn.execute("SELECT id FROM matters WHERE id = ? AND user_id = ?", (payload.matter_id, user.id)).fetchone()
            if not m:
                raise NotFoundError("Matter not found.")
        existing = conn.execute(
            "SELECT id FROM pinned_sections WHERE user_id = ? AND section_id = ? AND (matter_id = ? OR (matter_id IS NULL AND ? IS NULL))",
            (user.id, payload.section_id, payload.matter_id, payload.matter_id),
        ).fetchone()
        if existing:
            conn.execute("UPDATE pinned_sections SET note = ? WHERE id = ?", (payload.note.strip(), existing["id"]))
            return {"id": existing["id"], "status": "updated"}
        conn.execute(
            "INSERT INTO pinned_sections (id, user_id, matter_id, section_id, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (pid, user.id, payload.matter_id, payload.section_id, payload.note.strip(), now),
        )
    return {"id": pid, "status": "pinned", "created_at": now}


@router.patch("/pins/{pin_id}")
def update_pin_note(pin_id: str, payload: PinUpdate, user: AuthUser = Depends(require_csrf)) -> dict[str, str]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        cur = conn.execute(
            "UPDATE pinned_sections SET note = ? WHERE id = ? AND user_id = ?",
            (payload.note.strip(), pin_id, user.id),
        )
        if cur.rowcount == 0:
            raise NotFoundError("Pin not found.")
    return {"status": "updated"}


@router.delete("/pins/{pin_id}")
def delete_pin(pin_id: str, user: AuthUser = Depends(require_csrf)) -> dict[str, str]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        cur = conn.execute("DELETE FROM pinned_sections WHERE id = ? AND user_id = ?", (pin_id, user.id))
        if cur.rowcount == 0:
            raise NotFoundError("Pin not found.")
    return {"status": "deleted"}


# ---------------------------------------------------------------------------
# Search Prior Research
# ---------------------------------------------------------------------------

@router.get("/workspace/search")
def search_workspace(
    q: str = Query(..., min_length=2, max_length=200),
    user: AuthUser = Depends(get_current_user),
) -> dict[str, object]:
    settings = get_settings()
    like = f"%{q.strip()}%"
    with get_connection(settings.db_path) as conn:
        rows = conn.execute(
            """
            SELECT msg.id, msg.thread_id, msg.role, msg.content, msg.status, msg.created_at,
                   t.title AS thread_title, m.id AS matter_id, m.title AS matter_title
            FROM messages msg
            JOIN threads t ON t.id = msg.thread_id
            JOIN matters m ON m.id = t.matter_id
            WHERE t.user_id = ? AND (msg.content LIKE ? OR t.title LIKE ? OR m.title LIKE ?)
            ORDER BY msg.created_at DESC
            LIMIT 30
            """,
            (user.id, like, like, like),
        ).fetchall()
    return {"results": [dict(r) for r in rows]}


# ---------------------------------------------------------------------------
# Printable Research Note Export (HTML escaped against XSS!)
# ---------------------------------------------------------------------------

@router.get("/threads/{thread_id}/export", response_class=HTMLResponse)
def export_thread_printable(thread_id: str, user: AuthUser = Depends(get_current_user)) -> HTMLResponse:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        thr = conn.execute(
            """
            SELECT t.title AS thread_title, t.created_at, t.matter_id, m.title AS matter_title, m.description
            FROM threads t JOIN matters m ON m.id = t.matter_id
            WHERE t.id = ? AND t.user_id = ?
            """,
            (thread_id, user.id),
        ).fetchone()
        if not thr:
            raise NotFoundError("Thread not found.")

        msgs = conn.execute(
            "SELECT * FROM messages WHERE thread_id = ? ORDER BY created_at ASC", (thread_id,)
        ).fetchall()
        msg_blocks = []
        for msg in msgs:
            role_label = "Question" if msg["role"] == "user" else f"Research Output ({msg['mode_used'] or msg['status']})"
            body = html.escape(msg["content"]).replace("\n", "<br/>")
            cites_html = ""
            if msg["role"] == "assistant":
                cites = conn.execute(
                    """
                    SELECT c.quoted_text, c.verification_status, c.is_endorsed,
                           s.canonical_ref, s.title, s.page_start, s.applicability_status,
                           d.title AS doc_title, v.source_url
                    FROM citations c
                    JOIN sections s ON s.id = c.section_id
                    JOIN document_versions v ON v.id = s.doc_version_id
                    JOIN documents d ON d.id = v.document_id
                    WHERE c.message_id = ?
                    """,
                    (msg["id"],),
                ).fetchall()
                if cites:
                    items = []
                    for c in cites:
                        src_link = (
                            f'<a href="{html.escape(c["source_url"], quote=True)}">{html.escape(c["source_url"])}</a>'
                            if c["source_url"]
                            else "Local corpus upload"
                        )
                        tag = "VERIFIED" if c["verification_status"].startswith("verified") else html.escape(c["verification_status"].upper())
                        items.append(
                            f"<li><strong>{html.escape(c['doc_title'])}, {html.escape(c['canonical_ref'])}</strong> "
                            f"[{tag} · {html.escape(c['applicability_status'])}]"
                            + (f" (p.{c['page_start']})" if c["page_start"] else "")
                            + f"<blockquote>&ldquo;{html.escape(c['quoted_text'])}&rdquo;</blockquote>"
                            + f"<div class='src'>Source: {src_link}</div></li>"
                        )
                    cites_html = "<h4>Citations &amp; Evidence</h4><ul>" + "".join(items) + "</ul>"
            msg_blocks.append(
                f"<section class='msg {html.escape(msg['role'])}'>"
                f"<div class='meta'><strong>{html.escape(role_label)}</strong> · {html.escape(msg['created_at'])}</div>"
                f"<div class='body'>{body}</div>{cites_html}</section>"
            )

        pins = conn.execute(
            """
            SELECT p.note, p.created_at, s.canonical_ref, s.title, d.title AS doc_title, v.source_url
            FROM pinned_sections p
            JOIN sections s ON s.id = p.section_id
            JOIN document_versions v ON v.id = s.doc_version_id
            JOIN documents d ON d.id = v.document_id
            WHERE p.user_id = ? AND p.matter_id = ?
            ORDER BY p.created_at DESC
            """,
            (user.id, thr["matter_id"]),
        ).fetchall()
        pins_html = ""
        if pins:
            p_items = [
                f"<li><strong>{html.escape(p['doc_title'])}, {html.escape(p['canonical_ref'])}</strong>"
                + (f" — {html.escape(p['title'])}" if p["title"] else "")
                + (f"<div class='note'>Note: {html.escape(p['note'])}</div>" if p["note"] else "")
                + (f"<div class='src'>Source: {html.escape(p['source_url'])}</div>" if p["source_url"] else "")
                + "</li>"
                for p in pins
            ]
            pins_html = "<h2>Pinned Evidence for Matter</h2><ul>" + "".join(p_items) + "</ul>"

    exported_at = _now()
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>LexTrace AI Research Note — {html.escape(thr['thread_title'])}</title>
<style>
  body {{ font-family: Georgia, serif; max-width: 820px; margin: 32px auto; color: #0f172a; line-height: 1.55; padding: 0 20px; }}
  header {{ border-bottom: 3px solid #0b1628; padding-bottom: 12px; margin-bottom: 24px; }}
  h1 {{ margin: 0; font-size: 22px; color: #0b1628; }}
  .sub {{ font-family: system-ui, sans-serif; font-size: 12px; color: #475569; margin-top: 6px; }}
  .msg {{ border: 1px solid #cbd5e1; border-radius: 6px; padding: 14px 16px; margin-bottom: 16px; page-break-inside: avoid; }}
  .msg.user {{ background: #f8fafc; }}
  .meta {{ font-family: system-ui, sans-serif; font-size: 11px; color: #475569; margin-bottom: 8px; }}
  blockquote {{ margin: 6px 0; padding-left: 10px; border-left: 3px solid #b08d57; color: #334155; font-size: 13px; }}
  .src, .note {{ font-family: system-ui, sans-serif; font-size: 11px; color: #475569; }}
  .disclaimer {{ margin-top: 28px; padding-top: 10px; border-top: 1px solid #cbd5e1; font-family: system-ui, sans-serif; font-size: 11px; color: #64748b; }}
  @media print {{ .no-print {{ display: none; }} }}
</style></head>
<body>
<button class="no-print" onclick="window.print()" style="margin-bottom:16px;padding:6px 14px;cursor:pointer;">Print / Save as PDF</button>
<header>
  <h1>{html.escape(thr['matter_title'])} — {html.escape(thr['thread_title'])}</h1>
  <div class="sub">Prepared by {html.escape(user.full_name)} ({html.escape(user.email)}) · Exported {html.escape(exported_at)} · LexTrace AI</div>
</header>
{''.join(msg_blocks) or '<p>No research messages recorded yet.</p>'}
{pins_html}
<div class="disclaimer">Disclaimer: This research note is generated by LexTrace AI from indexed statutory text for legal research purposes only. It does not constitute legal advice. Verify final citations and commencement notifications against official Gazette publications.</div>
</body></html>"""
    return HTMLResponse(content=page, headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'"})
