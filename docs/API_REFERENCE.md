# API Reference — LexTrace AI (`v1.0.0`)

Interactive OpenAPI docs are automatically served at **`/docs`** when the FastAPI backend is running.

State-changing authenticated endpoints (`POST`, `PUT`, `PATCH`, `DELETE`) require BOTH:
- `lextrace_session` HttpOnly session cookie
- `X-CSRF-Token` header matching the token returned by `/api/auth/login`, `/api/auth/register`, or `/api/auth/me`

| Group | Method | Endpoint | Auth | Purpose |
|---|---|---|---|---|
| **Health** | `GET` | `/api/health` | Public | Liveness probe, mode, external LLM flag |
| | `GET` | `/api/ready` | Public | Readiness probe (DB + FTS5 + corpus count) |
| **Auth** | `POST` | `/api/auth/register` | Public | Create associate account (Argon2id) & start session |
| | `POST` | `/api/auth/login` | Public | Authenticate & issue HttpOnly cookie + CSRF token |
| | `POST` | `/api/auth/logout` | Session + CSRF | Revoke session server-side & clear cookie |
| | `GET` | `/api/auth/me` | Session | Current user profile & CSRF token |
| **Corpus** | `GET` | `/api/documents` | Public | List active legal documents, SHA-256, applicability, warnings |
| | `POST` | `/api/documents/upload` | Session + CSRF | Upload PDF/HTML (`multipart/form-data`), validate, deduplicate, index |
| | `GET` | `/api/documents/{doc_version_id}/sections` | Public | Hierarchical section/rule tree |
| | `GET` | `/api/sections/search?q=&top_k=` | Public | Hybrid search (explicit ref + FTS5 BM25 + BGE ONNX RRF) |
| | `GET` | `/api/sections/{section_id}` | Public | Exact full statutory text, source URL, cross-references |
| **Research** | `POST` | `/api/research/ask` | Public (rate-limited) | Direct cited Q&A via bounded orchestrator |
| **Workspace** | `GET/POST` | `/api/matters` | Session (+CSRF on POST) | List or create legal matters |
| | `PATCH/DELETE` | `/api/matters/{matter_id}` | Session + CSRF | Rename or delete own matter |
| | `GET` | `/api/matters/{matter_id}/threads` | Session | List research threads in own matter |
| | `POST` | `/api/threads` | Session + CSRF | Create research thread in own matter |
| | `GET/DELETE` | `/api/threads/{thread_id}` | Session (+CSRF on DEL) | Fetch thread messages + citations or delete |
| | `POST` | `/api/threads/{thread_id}/ask` | Session + CSRF | Ask follow-up question in thread (persists messages, citations, tool traces) |
| | `GET` | `/api/threads/{thread_id}/export` | Session | XSS-escaped printable HTML research note |
| | `GET/POST` | `/api/pins` | Session (+CSRF on POST) | List or pin statutory section with note |
| | `PATCH/DELETE` | `/api/pins/{pin_id}` | Session + CSRF | Edit note or unpin section |
| | `GET` | `/api/workspace/search?q=` | Session | Search across user's own research history |
| **Evaluation** | `GET` | `/api/eval/runs` | Session | Historical benchmark runs |
| | `GET` | `/api/eval/runs/{run_id}` | Session | Per-question benchmark results |
| | `POST` | `/api/eval/run?dataset=dataset_40` | Session + CSRF | Run live pipeline against `dataset_40` or `holdout_unseen` |
| **System** | `GET` | `/api/system/status` | Public | DB/FTS5/ONNX/LLM status (secrets redacted) & privacy disclosure |
| | `POST` | `/api/system/embeddings/rebuild` | Session + CSRF | Rebuild local ONNX vector index |
| | `GET` | `/api/system/logs` | Session | Privacy-safe `audit_logs`, latency summary, and `tool_logs` |
