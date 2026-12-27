# Troubleshooting — LexTrace AI

| Symptom | Likely Cause | Fix |
|---|---|---|
| `docker: command not found` | Docker Desktop not installed or not on PATH | Install Docker Desktop (Windows: enable WSL 2 backend) or use Option B local Python venv setup in `README.md`. |
| `401 Authentication required` on workspace routes | Session cookie expired or not logged in | Sign in again at the Login screen. |
| `403 Invalid or missing CSRF token` | Direct `curl`/Postman POST without `X-CSRF-Token` | Pass the `csrf_token` returned by `/api/auth/login` or `/api/auth/me` in the `X-CSRF-Token` header. |
| `semantic_used: false` in retrieval diagnostics | `vectors.npy` not yet built or `EMBEDDING_ENABLED=false` | Run `python scripts/build_embeddings.py` (or click **Rebuild Vector Index** in Settings) and set `EMBEDDING_ENABLED=true`. |
| `409 Conflict` when uploading PDF/HTML | Exact same file (identical SHA-256) already indexed | Deduplication working as intended. Upload a new version or inspect the existing document in Library. |
| `422 File content does not match a valid PDF signature` | Renamed non-PDF or corrupted file | Ensure the file begins with `%PDF-` magic bytes and is under 25 MB. |
| LLM falls back to Extractive Mode | Missing API key, timeout, HTTP 429/5xx, or invalid JSON | Check `.env` provider settings and `/api/system/status`; inspect `llm_fallback_reason` in response diagnostics. |
| Slow first query (~1 s), fast subsequent (~25 ms) | One-time ONNX Runtime model load into RAM | Normal cold-start behavior; subsequent queries hit warm memory. |
| Hindi lines warning in DPDP Rules 2025 | Official Gazette PDF is bilingual (pp. 1–23 Hindi, pp. 24–41 English) | Expected and honestly disclosed; English text is fully indexed (23/23 rules) and original bilingual PDF is preserved. |
| Windows `huggingface_hub` symlink warning | Developer Mode disabled on Windows | Safe to ignore — model caches and runs normally inside `data/storage/models`. |
