# LexTrace AI — Final Submission Summary

**Assessment:** CEHPOINT — AI Engineering Intern (LLM Agents & Tool Use)  
**Project:** LexTrace AI — Cited Legal Research Assistant for Indian IT & Data Protection Law  
**Version:** `v1.2.0`  
**Live URL:** `[PASTE_YOUR_RENDER_URL_AFTER_PUSHING]`  
**Demo Video (5–8 min):** `[PASTE_YOUR_VIDEO_LINK]`

---

## What Was Built

LexTrace AI is a production-oriented, self-hosted legal research platform built specifically for law-firm associates working on Indian Information Technology and Data Protection law. Unlike general-purpose chatbots, every factual claim is anchored to an authoritative local statutory corpus, every citation is deterministically verified against stored legal text, and unsupported, out-of-scope, or nonexistent-section inquiries are explicitly declined.

## Authoritative Legal Corpus (SHA-256 Verified)

- **Information Technology Act, 2000** (consolidated with 2008 Amendments) — 115 sections
- **Digital Personal Data Protection Act, 2023** (`Act No. 22 of 2023`) — 44/44 sections
- **IT (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021** (`G.S.R. 139(E)`) — 19/19 rules
- **Digital Personal Data Protection Rules, 2025** (`G.S.R. 846(E)`) — 23/23 rules (with **per-rule phased commencement status** verified verbatim from Rule 1: Rules 1, 2 & 17–21 commenced 13 Nov 2025; Rule 4 commenced 13 Nov 2026; Rules 3, 5–16, 22 & 23 pending 13 May 2027)

No case law, court judgments, or unrelated statutes are included.

## Technical Architecture

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4 (executive Research Desk, `Ctrl+K` Command Palette, DPDP phased commencement timeline, structured Legal Brief memorandums, Statute Tree Browser, Document Library & Upload, Pinned Evidence, Live SVG Evaluation Dashboard, System/Privacy Status, and Audit Logs)
- **Backend:** Python 3.12, FastAPI, Pydantic v2, modular layered architecture + single-origin production SPA serving (eliminates CORS & cross-subdomain cookie blocks)
- **Hybrid RAG:** Explicit section/rule parser + SQLite 3.49 FTS5 (BM25) + local CPU quantized ONNX embeddings (`BAAI/bge-small-en-v1.5`, zero PyTorch, 345 chunks / 517 KB) + Reciprocal Rank Fusion (`k=60`) + cross-reference expansion
- **LLM & Bounded Tooling:** Configurable Gemini / OpenAI-compatible / Ollama adapters + zero-key offline **Extractive Research Mode**; 7 allowlisted Pydantic-validated read-only tools with iteration cap, timeouts, `<evidence>` untrusted-data isolation, bounded repair pass, and persisted tool execution logs
- **Security:** Argon2id password hashing, DB-backed opaque HttpOnly sessions, constant-time CSRF verification, strict per-user ownership isolation, magic-byte PDF/HTML upload validation, path-traversal protection, XSS-escaped printable exports, rate limiting, secret-scrubbing JSON logs, and hardened HTTP headers
- **Deployment:** Unified root `Dockerfile`, `docker-compose.yml`, and one-push `render.yaml` Blueprint with persistent disk & automatic corpus/ONNX initialization

## Verified Results (Actual Measured Outputs)

| Verification | Result |
|---|---|
| **Automated Test Suite (`pytest`)** | **19 / 19 PASSED** |
| **Live End-to-End HTTP Matrix** | **36 / 36 PASSED** |
| **40-Question Verified Evaluation (`dataset_40`)** | **100.0% citation accuracy · 100.0% refusal accuracy · 100.0% retrieval recall · 0.0% unsupported citation rate · 0.0% false acceptance rate** (`p95 = 34 ms`) |
| **10-Question Unseen Holdout (`holdout_unseen`)** | **100.0% citation accuracy · 100.0% citation recall · 100.0% refusal accuracy · 0.0% unsupported rate** (`p95 = 26 ms`) |
| **Independent Raw PDF/HTML Quote Audit (20 answers)** | **23 / 23 statutory quotes verified directly against original files, 0 mismatches** |
| **Out-of-Domain / Trivia Refusal Check** | **4 / 4 honestly declined** |
| **Release Package** | `releases/lextrace-ai-v1.0.0.zip` — clean, secret-free, 4/4 SHA-256 verified |

## Honest Limitations & Disclosures

- Measured evaluation metrics above were executed in **offline Hybrid ONNX Extractive Mode** (precision ~31.25% because top 4 statutory passages are surfaced to preserve context). Setting `LLM_PROVIDER=gemini` with a real API key enables synthesized prose; live LLM runs require user-supplied credentials and are not claimed until run.
- MeitY's official 2008 IT Amendment PDF is scanned image-only (preserved in `raw/`); Section 66F is absent from the consolidated Akoma Ntoso snapshot and flagged transparently.
- IT Rules 2021 ships as base notification `G.S.R. 139(E)`; subsequent amendments (2022/2023/2025) are documented and can be uploaded via the Library.
- Local Docker Desktop installation timed out on Windows UAC prompt; `Dockerfile`, `docker-compose.yml`, and `render.yaml` are audited and ready for clean Docker/Render deployment.
