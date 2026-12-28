# LexTrace AI — Cited Legal Research Assistant for Indian IT & Data Protection Law

<p align="center">
  <img src="frontend/public/images/hero-legal-ai.png" alt="LexTrace AI — Verified Statutory Citation Network" width="100%" />
</p>

**LexTrace AI** is a self-hosted, citation-verified legal research workspace built for law-firm associates working on Indian IT and Data Protection law. Every substantive claim links to an exact, deterministically verified statutory provision — and unsupported, out-of-scope, or nonexistent-section questions receive an honest refusal.

### Agent & Hybrid RAG Workflow Diagram

<p align="center">
  <img src="frontend/public/images/verified-corpus.png" alt="LexTrace AI — End-to-End Bounded Workflow Diagram" width="100%" />
</p>

**Live Demo:** https://lextrace-ai.onrender.com · **Repository:** https://github.com/HarshaP28/LexTrace-AI

> **Disclaimer:** LexTrace AI is a professional legal research tool, **not** legal advice. Verify final citations and commencement notifications against official Gazette publications.

---

## Core Capabilities

- **Authoritative Preloaded Corpus (201 statutory sections & rules, SHA-256 verified):**
  - *Information Technology Act, 2000* (consolidated w/ 2008 Amendments) — 115 sections
  - *Digital Personal Data Protection Act, 2023* (`Act No. 22 of 2023`) — 44/44 sections
  - *IT (Intermediary Guidelines & Digital Media Ethics Code) Rules, 2021* (`G.S.R. 139(E)`) — 19/19 rules
  - *Digital Personal Data Protection Rules, 2025* (`G.S.R. 846(E)`) — 23/23 rules (with **per-rule phased commencement status** verified from Rule 1!)
- **Hybrid RAG Engine:** Explicit section/rule reference parser + SQLite FTS5 (BM25) + local CPU ONNX embeddings (`BAAI/bge-small-en-v1.5`, zero PyTorch!) + Reciprocal Rank Fusion (RRF, `k=60`) + statutory cross-reference expansion.
- **Bounded Tool Orchestrator:** 7 allowlisted, Pydantic-validated read-only research tools with max-iteration cap, timeouts, and persisted execution logs.
- **Deterministic Citation Verification & Honest Refusal:** Checks DB existence, retrieved-set membership, exact/normalized quote match, and applicability status (`ENACTED_COMMENCED`, `PARTIALLY_COMMENCED`, `ENACTED_PENDING_COMMENCEMENT`, `DRAFT`, `SUPERSEDED`). Bounded repair pass + hard refusal on unverified citations.
- **Full Authenticated Workspace:** Argon2id passwords, DB-backed HttpOnly sessions, CSRF protection, per-user isolation, legal matters, research threads, follow-ups, pinning, notes, research search, and XSS-escaped printable note export.
- **Live 40-Question Evaluation Dashboard:** Real pipeline execution (no hardcoded scores). See [docs/EVALUATION.md](docs/EVALUATION.md) for measured results (**100% citation accuracy, 100% refusal accuracy, 0% unsupported citation rate** in Extractive Mode).
- **Offline Extractive Mode by Default:** Works out-of-the-box with **zero API keys**. Configure Gemini, OpenAI-compatible, or Ollama in `.env` when you want synthesized LLM answers.

---

## Quick Start — Option A: Docker Compose (Recommended, < 10 min)

**Prerequisites:** Docker Desktop (Windows/macOS) or Docker Engine + Compose v2 (Linux).

```bash
cp .env.example .env
# Optional: set LLM_PROVIDER=gemini and GEMINI_API_KEY=... in .env
# Leave LLM_PROVIDER=extractive for 100% offline zero-key operation.

docker compose up --build
```

Open **http://localhost:3000** in your browser.

Default demo account (change in `.env` before deploying publicly):
- **Email:** `associate@lextrace.local`
- **Password:** `ChangeMe!LexTrace2026`

To stop or completely remove containers + persistent volume:
```bash
docker compose down        # stop (keeps database & uploads)
docker compose down -v     # full uninstall (deletes persistent data volume)
```

---

## Quick Start — Option B: Local Development (Windows PowerShell)

**Prerequisites:** Python 3.12+, Node.js 20+.

```powershell
# 1. Backend virtual environment & pinned dependencies
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt

# 2. Optional local config
Copy-Item .env.example .env

# 3. Bootstrap SQLite + FTS5 legal corpus (201 sections/rules)
backend\.venv\Scripts\python.exe scripts\bootstrap_corpus.py --reset

# 4. Build local ONNX BGE-small vector index (~67 MB one-time download, 345 chunks)
backend\.venv\Scripts\python.exe scripts\build_embeddings.py

# 5. Terminal 1 — Start FastAPI backend
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000

# 6. Terminal 2 — Install & start React frontend
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173**.

---

## Local Development — Linux / macOS

```bash
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cp .env.example .env
backend/.venv/bin/python scripts/bootstrap_corpus.py --reset
backend/.venv/bin/python scripts/build_embeddings.py

# Terminal 1
backend/.venv/bin/uvicorn app.main:app --app-dir backend --reload --port 8000
# Terminal 2
cd frontend && npm ci && npm run dev
```

---

## Running Tests & Live Evaluation

```powershell
# Automated backend suite (19 tests: auth, CSRF, isolation, hybrid ONNX, tools, LLM mocks, refusals)
backend\.venv\Scripts\pytest.exe backend\tests -v

# Live 40-question + 10-question holdout evaluation (real pipeline)
backend\.venv\Scripts\python.exe scripts\run_eval.py

# Frontend TypeScript check & production build
cd frontend; npm run build
```

---

## LLM Provider Configuration (`.env`)

| Mode | `.env` Settings | Data Privacy |
|---|---|---|
| **Extractive (Default)** | `LLM_PROVIDER=extractive` | 100% offline, zero data leaves machine |
| **Gemini API** | `LLM_PROVIDER=gemini`, `GEMINI_API_KEY=...`, `GEMINI_MODEL=gemini-2.5-flash` | External API (disclosed in UI) |
| **OpenAI-Compatible** | `LLM_PROVIDER=openai_compat`, `OPENAI_COMPAT_BASE_URL=...`, `OPENAI_COMPAT_API_KEY=...`, `OPENAI_COMPAT_MODEL=...` | External API (disclosed in UI) |
| **Local Ollama** | `LLM_PROVIDER=ollama`, `OLLAMA_BASE_URL=http://localhost:11434`, `OLLAMA_MODEL=llama3.2:3b` | 100% local |

Never commit `.env` or API keys to Git.

---

## Documentation Index

- [ARCHITECTURE.md](ARCHITECTURE.md) — System, ER, data-flow & sequence diagrams
- [SECURITY.md](SECURITY.md) — Threat model, controls & disclosure policy
- [CHANGELOG.md](CHANGELOG.md) — Version history
- [CONTRIBUTING.md](CONTRIBUTING.md) — Development workflow
- [docs/LEGAL_CORPUS.md](docs/LEGAL_CORPUS.md) — Official sources, SHA-256 hashes & limitations
- [docs/API_REFERENCE.md](docs/API_REFERENCE.md) — REST API endpoints
- [docs/EVALUATION.md](docs/EVALUATION.md) — Live benchmark methodology & real results
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — Production & cloud hosting guide
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) — Common errors & fixes
- [docs/INTERVIEW_PREPARATION.md](docs/INTERVIEW_PREPARATION.md) — Technical walkthrough & Q&A
- [eval/manual_review_log.md](eval/manual_review_log.md) — Manual audit of 20 generated answers
