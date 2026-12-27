# Interview Preparation & Technical Mentorship Guide

Designed to help you confidently explain, defend, debug, and extend **LexTrace AI** during CEHPOINT's technical review.

## 1. 60-Second Elevator Pitch
> "LexTrace AI is a self-hosted, citation-verified legal research assistant for Indian IT and Data Protection law. It indexes 4 authoritative statutes — 201 sections and rules including the IT Act 2000, DPDP Act 2023, IT Rules 2021, and the notified DPDP Rules 2025 with rule-level phased commencement dates. Retrieval combines explicit section parsing, SQLite FTS5 BM25, and local quantized ONNX BGE-small embeddings fused via Reciprocal Rank Fusion. Every citation is deterministically verified against stored statutory text before display, unsupported or nonexistent-section queries are honestly refused, and on a live 40-question verified benchmark it achieves 100% citation accuracy, 100% refusal accuracy, and 0% unsupported citations."

## 2. 5–8 Minute Live Demo Plan
1. **Problem & Login (30s):** Show Argon2id login + HttpOnly session + explain offline zero-key default vs opt-in external LLM disclosure.
2. **Authoritative Library & Provenance (1m):** Show 4 statutes, SHA-256 hashes, Gazette extraction notices, and DPDP Rules 2025 Rule 1 phased commencement (Rules 1/2/17–21 commenced Nov 2025; Rule 4 Nov 2026; Rules 3/5–16/22–23 pending May 2027).
3. **Cited Research + Click-to-Verify (2m):** Ask *"When do Rule 4 and Rule 7 of DPDP Rules 2025 come into force?"* and *"What is intermediary safe harbour under Section 79?"* Click a citation → open exact statutory text → pin it with a note → click cross-reference.
4. **Honest Refusal & Safety (1m):** Ask *"Section 999 of IT Act"* and *"Does GDPR Article 17 bind Indian banks?"* → show refusal + unendorsed closest provisions.
5. **Printable Export (45s):** Open Printable Note → show formatted HTML export with citations, pinned evidence, source links, and XSS safety.
6. **Live Evaluation Dashboard & Logs (1m):** Show real 40-Q metrics, honest precision trade-off explanation, and tool execution traces.

## 3. High-Probability Technical Interview Questions & Answers

**Q1: Why ONNX `fastembed` (`bge-small-en-v1.5`) instead of `sentence-transformers`?**
- *Simple:* Same accuracy, 10× lighter!
- *Technical:* `sentence-transformers` pulls PyTorch (~2 GB wheel, 500–800 MB RAM). Our laptop had ~0.66 GB free RAM. `fastembed` runs quantized INT8 ONNX via `onnxruntime` (~67 MB on disk, <150 MB RAM, 22–27 ms p95 latency for full hybrid retrieval).

**Q2: Why Reciprocal Rank Fusion (RRF) instead of averaging BM25 and cosine scores?**
- BM25 scores are unbounded positive floats (e.g., 2.1 to 18.4), while cosine similarity is bounded `[0, 1]`. Adding them directly lets BM25 dominate unpredictably. RRF converts each list to ranks: `sum(weight / (60 + rank))` — completely scale-invariant, deterministic, and simple to debug.

**Q3: How did you prevent hallucinated citations?**
- Three defenses: (1) structured JSON output requiring exact `section_id` and verbatim `quoted_text`, (2) deterministic post-generation verifier checking DB existence, retrieved-set membership, and exact/normalized substring match, (3) one bounded repair pass, followed by **hard refusal** if any citation still fails.

**Q4: What real bugs did you hit and how did you debug them?**
- *DPDP Act 2023 parsed only 2/44 sections:* PyMuPDF `sort=True` put Gazette marginal notes to the left of section numbers (`Definitions.   2. In this Act...`). Switching to natural reading order (`sort=False`) fixed it to 44/44.
- *IT Rules 2021 missed Rule 3:* Standalone `3.` wrapped onto its own line before the title. A general 4-line merge pass fixed IT Rules to 19/19 and DPDP Rules to 23/23.
- *Eval runner initially showed 0%:* `_norm_ref` uppercased `short_code` while `expected_set` lowercased it. Fixing case normalization immediately reflected the real 100% score.

**Q5: How do you protect against prompt injection in uploaded PDFs/HTML?**
- Hard regex guard for blatant user-input injection before calling the LLM; HTML parser strips `<script>`, `<iframe>`, `<object>`, `<embed>`, `<form>`; document text is wrapped inside `<evidence>` tags with `</evidence>` escaped and treated strictly as untrusted data; tools are allowlisted read-only SQLite queries with Pydantic schemas.

**Q6: Why opaque DB-backed sessions instead of JWTs in `localStorage`?**
- `HttpOnly` cookies cannot be read by JavaScript (mitigating XSS token theft), and DB-backed sessions allow **instant server-side revocation** on logout. Plus we enforce `X-CSRF-Token` constant-time checks on all mutations.

**Q7: What would you improve next with more time?**
- Run the 40-Q eval live with Gemini 2.5 Flash to compare precision vs Extractive Mode; add OCR fallback (Tesseract) for scanned Gazette PDFs like the 2008 IT Amendment Act; ingest IT Rules 2023/2025 amendment notifications as separate linked versions; add Playwright browser E2E tests and a live cloud deployment URL.
