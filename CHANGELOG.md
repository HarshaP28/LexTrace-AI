# Changelog

All notable changes to **LexTrace AI** are documented here.

## [1.0.0] — 2026-12-27

### Day 1 — Corpus & Thin Slice (`b2649c7`)
- Acquired and SHA-256-verified 4 official Indian IT & Data Protection statutes/rules (`IT_ACT_2000`, `DPDP_ACT_2023`, `IT_RULES_2021`, `DPDP_RULES_2025`) — 201 statutory sections & rules.
- Built SQLite 3.49 + FTS5 schema, hierarchical statute parser (fixing Gazette marginal-note ordering and wrapped rule numbers), section-boundary chunker, deterministic citation verifier, and Day 1 3-pane React UI.
- Verified DPDP Rules, 2025 Rule 1 phased commencement dates directly from Official Gazette `G.S.R. 846(E)` and tagged every rule individually.

### Days 2–5 — Complete Production-Oriented Release
- **Hybrid RAG:** Installed `fastembed==0.10.0` (ONNX `BAAI/bge-small-en-v1.5`, zero PyTorch), built persistent NumPy vector index (345 chunks, 517 KB), and implemented Reciprocal Rank Fusion (`k=60`) with cross-reference expansion.
- **LLM & Bounded Agents:** Added Gemini REST, OpenAI-compatible, and Ollama adapters with timeouts, retries, structured JSON validation, `<evidence>` untrusted-data isolation, 7 allowlisted Pydantic-validated tools, bounded repair loop, and honest fallback/refusal.
- **Workspace & Security:** Added Argon2id authentication, DB-backed HttpOnly sessions, CSRF protection, rate limiting, strict per-user isolation, PDF/HTML uploads with dedup/versioning, matters, threads, follow-ups, pinning, notes, search, and XSS-escaped printable export.
- **Evaluation & Observability:** Authored verified 40-question (`dataset_40.json`) + 10-question unseen holdout (`holdout_unseen.json`) benchmarks, live Evaluation Dashboard, Settings/Status view, Usage & Latency Logs, and tool traces.
- **Real Measured Eval (Extractive Hybrid Mode):** 100.0% citation accuracy, 100.0% retrieval recall, 100.0% refusal accuracy, 0.0% unsupported citation rate, 0.0% false acceptance rate.
- **Deployment & Docs:** Added multi-stage `Dockerfile`s, `nginx.conf`, `docker-compose.yml`, 11 documentation files, manual 20-answer audit log, and release packager script.
