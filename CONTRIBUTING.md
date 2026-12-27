# Contributing to LexTrace AI

1. **Branching:** Create feature branches off `main`; keep commits focused (`feat(...)`, `fix(...)`, `docs(...)`, `test(...)`).
2. **Dependencies:** Pin direct versions in `backend/requirements.txt` and keep `frontend/package-lock.json` updated. Avoid introducing heavy runtimes (like PyTorch) without explicit justification.
3. **Corpus Integrity:** Never edit raw downloaded statutes in `data/corpus/raw/`. Record every new source URL, date, applicability status, and SHA-256 hash in `data/corpus/manifest.json` and `docs/LEGAL_CORPUS.md`. No case law or unrelated laws.
4. **Testing:** Before submitting any PR, run:
   ```powershell
   backend\.venv\Scripts\pytest.exe backend\tests -v
   backend\.venv\Scripts\python.exe scripts\run_eval.py
   cd frontend; npm run build
   ```
5. **Evaluation Integrity:** Never hardcode evaluation metrics, match by question ID, or tune prompts exclusively to memorize `dataset_40.json`. Verify generalizations on `holdout_unseen.json`.
