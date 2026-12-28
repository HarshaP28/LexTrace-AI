"""Comprehensive automated test suite (Days 2–5):
Auth, CSRF, per-user isolation, uploads, hybrid ONNX RRF retrieval, bounded tools,
LLM failure/hallucination guards, workspace CRUD, pinning, XSS-safe export, eval, and logs.
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
# pyrefly: ignore[missing-import]
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.agents.tools import ResearchToolchain
from app.core.config import get_settings
from app.core.errors import LexTraceError
from app.db.database import get_connection, init_db
from app.llm.base import LlmCitationClaim, LlmUsage, StructuredLegalAnswer
from app.main import app
from app.retrieval.hybrid import get_embedder, hybrid_retrieve
from app.retrieval.vector_store import VectorStore
from app.security.auth import ensure_seed_user


def _register_and_login(client: TestClient, tag: str) -> tuple[str, str]:
    email = f"{tag}_{uuid.uuid4().hex[:6]}@lextrace.test"
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": f"Test {tag}"},
    )
    assert r.status_code == 201, r.text
    return email, r.json()["csrf_token"]


@pytest.fixture(autouse=True)
def _ensure_db() -> None:
    s = get_settings()
    init_db(s.db_path)
    with get_connection(s.db_path) as conn:
        ensure_seed_user(conn)


def test_auth_csrf_and_logout_revocation() -> None:
    c = TestClient(app)
    # Unauthenticated access rejected
    assert c.get("/api/matters").status_code == 401
    assert c.get("/api/system/logs").status_code == 401

    email, csrf = _register_and_login(c, "auth")
    assert c.get("/api/auth/me").status_code == 200

    # Missing CSRF token MUST be rejected with 403
    assert c.post("/api/matters", json={"title": "No CSRF Matter"}).status_code == 403
    assert c.post("/api/matters", json={"title": "Wrong CSRF"}, headers={"X-CSRF-Token": "bad"}).status_code == 403

    # Valid CSRF succeeds
    r = c.post("/api/matters", json={"title": "Valid Matter"}, headers={"X-CSRF-Token": csrf})
    assert r.status_code == 201

    # Logout revokes session immediately
    out = c.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 200
    assert c.get("/api/auth/me").status_code == 401

    # Re-login works with Argon2id
    login = c.post("/api/auth/login", json={"email": email, "password": "StrongPassword!123"})
    assert login.status_code == 200
    assert c.post("/api/auth/login", json={"email": email, "password": "WrongPassword"}).status_code == 401


def test_strict_per_user_data_isolation_and_xss_safe_export() -> None:
    ca = TestClient(app)
    cb = TestClient(app)
    _, csrf_a = _register_and_login(ca, "alice")
    _, csrf_b = _register_and_login(cb, "bob")

    # Alice creates matter with XSS payload in title
    ma = ca.post(
        "/api/matters",
        json={"title": "Matter <script>alert(1)</script>"},
        headers={"X-CSRF-Token": csrf_a},
    ).json()
    ta = ca.post(
        "/api/threads",
        json={"matter_id": ma["id"], "title": "Thread <img src=x onerror=alert(2)>"},
        headers={"X-CSRF-Token": csrf_a},
    ).json()

    # Alice asks question, pins section
    ask = ca.post(
        f"/api/threads/{ta['id']}/ask",
        json={"question": "What does Section 79 of the IT Act, 2000 state?"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert ask.status_code == 200
    sec_id = ask.json()["citations"][0]["section_id"]
    pin = ca.post(
        "/api/pins",
        json={"section_id": sec_id, "matter_id": ma["id"], "note": "Check proviso <b>note</b>"},
        headers={"X-CSRF-Token": csrf_a},
    )
    assert pin.status_code == 201
    pin_id = pin.json()["id"]

    # Bob MUST NOT read, rename, delete, or export Alice's data
    assert cb.get(f"/api/matters/{ma['id']}/threads").status_code == 404
    assert cb.patch(f"/api/matters/{ma['id']}", json={"title": "Hijacked"}, headers={"X-CSRF-Token": csrf_b}).status_code == 404
    assert cb.delete(f"/api/matters/{ma['id']}", headers={"X-CSRF-Token": csrf_b}).status_code == 404
    assert cb.get(f"/api/threads/{ta['id']}").status_code == 404
    assert cb.get(f"/api/threads/{ta['id']}/export").status_code == 404
    assert cb.delete(f"/api/pins/{pin_id}", headers={"X-CSRF-Token": csrf_b}).status_code == 404
    assert cb.get("/api/pins").json()["pins"] == []

    # Alice's printable HTML export escapes all injected HTML/JS
    exp = ca.get(f"/api/threads/{ta['id']}/export")
    assert exp.status_code == 200
    assert "<script>alert(1)</script>" not in exp.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in exp.text
    assert "<img src=x" not in exp.text

    # Workspace search only returns Alice's own messages
    assert len(ca.get("/api/workspace/search?q=Section 79").json()["results"]) >= 1
    assert len(cb.get("/api/workspace/search?q=Section 79").json()["results"]) == 0

    # Clean up Alice's matter
    assert ca.delete(f"/api/matters/{ma['id']}", headers={"X-CSRF-Token": csrf_a}).status_code == 200


def test_hybrid_onnx_retrieval_and_section_search_api() -> None:
    s = get_settings()
    store = VectorStore(s.vector_path)
    assert store.is_ready(), "ONNX vector index should be built before running full suite"
    embedder = get_embedder(s.embedding_model, s.resolve_path(s.embedding_cache_dir))

    with get_connection(s.db_path) as conn:
        hits, diag = hybrid_retrieve(
            conn,
            "What happens if a firm fails to keep customer data secure and suffers a breach?",
            top_k=5,
            vector_store=store,
            embedder=embedder,
        )
    assert diag["semantic_used"] is True
    assert diag["retrieval_mode"] == "explicit_ref+fts5+bge_onnx_rrf"
    assert len(hits) >= 3

    c = TestClient(app)
    sr = c.get("/api/sections/search?q=parental%20consent%20children%20data&top_k=5")
    assert sr.status_code == 200
    assert sr.json()["diagnostics"]["semantic_used"] is True
    assert any(h["short_code"] in {"DPDP_ACT_2023", "DPDP_RULES_2025"} for h in sr.json()["results"])


def test_bounded_toolchain_validation_and_applicability() -> None:
    s = get_settings()
    with get_connection(s.db_path) as conn:
        tc = ResearchToolchain(conn, request_id="test_req")
        sec = tc.retrieve_section({"canonical_ref": "Rule 7", "short_code": "DPDP_RULES_2025"})
        assert sec is not None
        app_info = tc.check_document_applicability({"section_id": sec.section_id})
        assert app_info["applicability_status"] == "ENACTED_PENDING_COMMENCEMENT"
        assert app_info["is_enforceable_now"] is False
        xr = tc.resolve_cross_reference({"section_id": sec.section_id})
        assert isinstance(xr, list)
        sup = tc.assess_evidence_support({
            "claim_text": "Data fiduciary must intimate personal data breach to Board",
            "quoted_text": "On becoming aware of any personal data breach, the Data Fiduciary shall intimate the Board",
        })
        assert sup["supported"] is True
        assert len(tc.logs) == 4


def test_upload_endpoint_validates_deduplicates_and_versions() -> None:
    c = TestClient(app)
    _, csrf = _register_and_login(c, "uploader")
    html_bytes = f"<!doctype html><html><body><h1>1. Short Title. — Unique rule {uuid.uuid4().hex}.</h1><script>evil()</script></body></html>".encode("utf-8")

    # Reject spoofed PDF
    bad = c.post(
        "/api/documents/upload",
        files={"file": ("bad.pdf", b"not a pdf", "application/pdf")},
        data={"title": "Bad", "short_code": "BAD_PDF"},
        headers={"X-CSRF-Token": csrf},
    )
    assert bad.status_code == 422

    # Valid HTML upload succeeds
    short_code = f"TEST_CYBER_{uuid.uuid4().hex[:5].upper()}"
    ok = c.post(
        "/api/documents/upload",
        files={"file": ("custom_rules.html", html_bytes, "text/html")},
        data={
            "title": "Test Custom Cyber Rules",
            "short_code": short_code,
            "doc_type": "rules",
            "applicability_status": "DRAFT",
        },
        headers={"X-CSRF-Token": csrf},
    )
    try:
        assert ok.status_code == 201, ok.text
        assert ok.json()["parse_status"] in {"parsed", "partial"}

        # Duplicate upload returns 409 Conflict
        dup = c.post(
            "/api/documents/upload",
            files={"file": ("renamed.html", html_bytes, "text/html")},
            data={"title": "Dup", "short_code": "DUP_CODE"},
            headers={"X-CSRF-Token": csrf},
        )
        assert dup.status_code == 409
    finally:
        # Clean up test document & rebuild vector index so live corpus stays spotless
        s = get_settings()
        with get_connection(s.db_path) as conn:
            conn.execute("DELETE FROM documents WHERE short_code = ?", (short_code,))
            conn.execute("DELETE FROM sections_fts WHERE short_code = ?", (short_code,))
            if s.embedding_enabled:
                VectorStore(s.vector_path).rebuild(
                    conn, get_embedder(s.embedding_model, s.resolve_path(s.embedding_cache_dir))
                )


def test_llm_timeout_falls_back_honestly_and_hallucinated_quote_is_refused() -> None:
    c = TestClient(app)

    # 1. Simulate LLM timeout -> must gracefully fall back to extractive mode (never crash / never fake grounded!)
    failing_provider = MagicMock()
    failing_provider.generate_structured.side_effect = LexTraceError("timeout", status_code=504, code="llm_timeout")
    with patch("app.agents.orchestrator.build_llm_provider", return_value=failing_provider):
        r = c.post("/api/research/ask", json={"question": "What does Section 43A of IT Act say?"})
        assert r.status_code == 200
        body = r.json()
        assert body["mode_used"] == "extractive"
        assert "llm_fallback_reason" in body["retrieval_diagnostics"]

    # 2. Simulate LLM hallucinating a fake quotation -> verifier rejects & repair fails -> MUST REFUSE!
    bad_llm = MagicMock()
    bad_llm.generate_structured.return_value = (
        StructuredLegalAnswer(
            refused=False,
            answer_markdown="Section 43A imposes Rs 999 crore automatic penalty.",
            citations=[
                LlmCitationClaim(
                    section_id="sec_fake_nonexistent",
                    claim_text="Rs 999 crore automatic penalty",
                    quoted_text="automatic penalty of rupees nine hundred ninety nine crore",
                )
            ],
        ),
        LlmUsage(provider="gemini", model_name="mock-gemini", external_used=True),
    )
    with patch("app.agents.orchestrator.build_llm_provider", return_value=bad_llm):
        r2 = c.post("/api/research/ask", json={"question": "What does Section 43A of IT Act say?"})
        assert r2.status_code == 200
        b2 = r2.json()
        assert b2["status"] == "refused"
        assert b2["refusal_reason"] == "citation_verification_failed"
        assert b2["citations"] == []


def test_system_status_redacts_secrets_and_logs_exist() -> None:
    c = TestClient(app)
    st = c.get("/api/system/status")
    assert st.status_code == 200
    text = st.text.lower()
    assert "api_key" not in text
    assert "password" not in text
    assert st.json()["embeddings"]["index_ready"] is True

    _, csrf = _register_and_login(c, "ops")
    logs = c.get("/api/system/logs")
    assert logs.status_code == 200
    assert logs.json()["summary"]["total_requests"] >= 1

    runs = c.get("/api/eval/runs")
    assert runs.status_code == 200
    assert len(runs.json()["runs"]) >= 1
    assert runs.json()["runs"][0]["passed"] is True
    assert csrf


def test_long_quote_schema_and_invalid_json_wrapped_cleanly() -> None:
    from app.llm.providers import _is_usable_key, _parse_structured_answer
    import json

    assert _is_usable_key("PASTE_YOUR_DEEPSEEK_API_KEY_HERE") is False
    assert _is_usable_key("") is False
    assert _is_usable_key("sk-real-key-value") is True

    # Verbatim statutory quote > 600 chars must validate (previous root cause of HTTP 500!)
    long_quote = "Whoever publishes or transmits material containing sexually explicit act " * 14  # >1000 chars
    raw = json.dumps({
        "refused": False,
        "refusal_reason": None,
        "answer_markdown": "Valid long legal summary.",
        "citations": [{"section_id": "sec_123", "claim_text": "Claim", "quoted_text": long_quote}],
    })
    parsed = _parse_structured_answer(raw)
    assert len(parsed.citations[0].quoted_text) > 600

    # Malformed JSON must raise LexTraceError (502), never raw JSONDecodeError (500)
    with pytest.raises(LexTraceError) as exc1:
        _parse_structured_answer("{not valid json")
    assert exc1.value.code == "llm_invalid_json"

    # Schema failure (missing answer_markdown) must raise LexTraceError (502), never raw ValidationError (500)
    with pytest.raises(LexTraceError) as exc2:
        _parse_structured_answer(json.dumps({"refused": False, "citations": []}))
    assert exc2.value.code == "llm_invalid_schema"


def test_async_eval_job_endpoint_polls_and_validates() -> None:
    c = TestClient(app)
    _, csrf = _register_and_login(c, "evaljob")
    bad = c.post("/api/eval/start?dataset=nope", headers={"X-CSRF-Token": csrf})
    assert bad.status_code == 404
    missing = c.get("/api/eval/jobs/job_missing")
    assert missing.status_code == 404
    # Patch build_llm_provider to None so test stays fast & deterministic offline
    with patch("app.agents.orchestrator.build_llm_provider", return_value=None):
        st = c.post("/api/eval/start?dataset=holdout_unseen", headers={"X-CSRF-Token": csrf})
        assert st.status_code == 202, st.text
        job_id = st.json()["job_id"]
        import time
        for _ in range(40):
            poll = c.get(f"/api/eval/jobs/{job_id}")
            assert poll.status_code == 200
            if poll.json()["status"] in {"completed", "failed"}:
                assert poll.json()["status"] == "completed"
                assert poll.json()["result"]["passed"] is True
                return
            time.sleep(0.2)
        pytest.fail("Background eval job did not finish in time.")
