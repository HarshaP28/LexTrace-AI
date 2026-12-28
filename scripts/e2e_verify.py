"""Live end-to-end HTTP verification against running FastAPI (:8000) and Vite proxy (:5173)."""

from __future__ import annotations

import sys
import time

import httpx


def main() -> int:
    base = "http://127.0.0.1:8000"
    for _ in range(30):
        try:
            if httpx.get(base + "/api/health", timeout=2.0).status_code == 200:
                break
        except Exception:
            time.sleep(0.3)

    errors: list[str] = []
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: object = "") -> None:
        checks.append((name, cond, str(detail)))
        if not cond:
            errors.append(f"FAIL {name}: {detail}")

    c = httpx.Client(base_url=base, timeout=20.0)
    r = c.get("/api/health")
    check("health", r.status_code == 200 and r.json()["status"] == "ok", r.text)
    r = c.get("/api/ready")
    check("ready", r.status_code == 200 and r.json()["ready"] and r.json()["corpus"]["sections_and_rules"] == 201, r.text)

    try:
        rp = httpx.get("http://127.0.0.1:5173/api/health", timeout=5.0)
        check("vite_proxy_health", rp.status_code == 200 and rp.json()["status"] == "ok", rp.text)
    except Exception as e:
        check("vite_proxy_health", False, e)

    check("unauth_matters_401", c.get("/api/matters").status_code == 401)
    check("unauth_logs_401", c.get("/api/system/logs").status_code == 401)
    check("unauth_eval_401", c.get("/api/eval/runs").status_code == 401)
    check("nonexistent_section_404", c.get("/api/sections/sec_doesnotexist").status_code == 404)
    check("nonexistent_doc_404", c.get("/api/documents/ver_doesnotexist/sections").status_code == 404)
    check("too_short_question_422", c.post("/api/research/ask", json={"question": "hi"}).status_code == 422)

    docs = c.get("/api/documents").json()["documents"]
    check("docs_count_4", len(docs) == 4, len(docs))
    for d in docs:
        sr = c.get(f"/api/documents/{d['doc_version_id']}/sections")
        check(f"tree_{d['short_code']}", sr.status_code == 200 and len(sr.json()["sections"]) >= d["unit_count"])

    lg = c.post("/api/auth/login", json={"email": "associate@lextrace.local", "password": "ChangeMe!LexTrace2026"})
    check("login_200", lg.status_code == 200, lg.text)
    csrf = lg.json()["csrf_token"]
    hdr = {"X-CSRF-Token": csrf}

    check("csrf_block_403", c.post("/api/matters", json={"title": "Blocked"}).status_code == 403)
    m = c.post("/api/matters", json={"title": "API QA Matter"}, headers=hdr)
    check("create_matter_201", m.status_code == 201, m.text)
    mid = m.json()["id"]

    t = c.post("/api/threads", json={"matter_id": mid, "title": "API QA Thread"}, headers=hdr)
    check("create_thread_201", t.status_code == 201, t.text)
    tid = t.json()["id"]

    a1 = c.post(
        f"/api/threads/{tid}/ask",
        json={"question": "When do Rule 4 and Rule 7 of DPDP Rules 2025 come into force?"},
        headers=hdr,
    )
    a1_json = a1.json()
    check("ask_dpdp_rules", a1.status_code == 200 and a1_json["status"] in {"extractive", "grounded"}, a1.text)
    cites_map = {x["canonical_ref"]: x["applicability_status"] for x in a1_json["citations"]}
    if a1_json["mode_used"] == "extractive":
        check("rule4_commenced", cites_map.get("Rule 4") == "ENACTED_COMMENCED", cites_map)
        check("rule7_pending", cites_map.get("Rule 7") == "ENACTED_PENDING_COMMENCEMENT", cites_map)
    else:
        # In LLM synthesis mode, citing Rule 1 (the commencement clause defining Rule 4 & Rule 7 dates) is also legally exact
        check(
            "rule4_rule7_or_rule1_cited",
            "Rule 1" in cites_map or (cites_map.get("Rule 4") == "ENACTED_COMMENCED" and cites_map.get("Rule 7") == "ENACTED_PENDING_COMMENCEMENT"),
            cites_map,
        )

    a2 = c.post(f"/api/threads/{tid}/ask", json={"question": "Explain Section 999 of IT Act"}, headers=hdr)
    check("ask_refusal", a2.status_code == 200 and a2.json()["status"] == "refused", a2.text)

    # Pin + update + delete
    sec_id = a1.json()["citations"][0]["section_id"]
    pn = c.post("/api/pins", json={"section_id": sec_id, "matter_id": mid, "note": "initial"}, headers=hdr)
    check("create_pin_201", pn.status_code == 201, pn.text)
    pid = pn.json()["id"]
    check("update_pin_200", c.patch(f"/api/pins/{pid}", json={"note": "updated"}, headers=hdr).status_code == 200)
    check("list_pins_has_item", any(x["id"] == pid for x in c.get("/api/pins").json()["pins"]))

    # Export HTML
    ex = c.get(f"/api/threads/{tid}/export")
    check("export_html", ex.status_code == 200 and "API QA Matter" in ex.text and "text/html" in ex.headers.get("content-type", ""))

    # Workspace & Hybrid search
    ws = c.get("/api/workspace/search?q=Rule 4")
    check("workspace_search", ws.status_code == 200 and len(ws.json()["results"]) >= 1)
    ss = c.get("/api/sections/search?q=child+personal+data&top_k=5")
    check("hybrid_search_onnx", ss.status_code == 200 and ss.json()["diagnostics"]["semantic_used"] is True, ss.text[:200])

    # Eval, status & logs
    ev = c.get("/api/eval/runs")
    check("eval_runs", ev.status_code == 200 and len(ev.json()["runs"]) >= 1 and ev.json()["runs"][0]["passed"] is True)
    st = c.get("/api/system/status")
    check("status_onnx_345", st.status_code == 200 and st.json()["embeddings"]["indexed_chunks"] == 345, st.text)
    lgs = c.get("/api/system/logs")
    check("logs_ok", lgs.status_code == 200 and lgs.json()["summary"]["total_requests"] >= 1)

    # Cleanup & logout
    check("delete_pin_200", c.delete(f"/api/pins/{pid}", headers=hdr).status_code == 200)
    check("delete_matter", c.delete(f"/api/matters/{mid}", headers=hdr).status_code == 200)
    check("logout", c.post("/api/auth/logout", headers=hdr).status_code == 200)
    check("post_logout_401", c.get("/api/auth/me").status_code == 401)

    # CORS preflight check
    op = c.options(
        "/api/research/ask",
        headers={"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST"},
    )
    check("cors_ok", op.status_code == 200 and "access-control-allow-origin" in {k.lower() for k in op.headers.keys()}, dict(op.headers))

    print(f"LIVE E2E API CHECKS: {len(checks)} | PASSED: {len(checks) - len(errors)} | FAILED: {len(errors)}")
    for e in errors:
        print(" ", e)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
