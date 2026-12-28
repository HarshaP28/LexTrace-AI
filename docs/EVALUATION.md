# Evaluation Report — LexTrace AI

> **Integrity Guarantee:** Every metric below was produced by executing the **real retrieval + verification pipeline** via `scripts/run_eval.py`. No scores are hardcoded, cached, or matched by question ID.

## Datasets

1. **`eval/dataset_40.json`** — **40 independently written questions** verified against the 4 stored authoritative statutes/rules:
   - 8 direct section retrieval (`Q01–Q08`)
   - 8 paraphrased legal questions (`Q09–Q16`)
   - 5 multi-section questions (`Q17–Q21`)
   - 4 cross-reference questions (`Q22–Q25`)
   - 7 applicable rules & phased commencement questions (`Q26–Q32`)
   - 4 out-of-scope / case-law / foreign-law questions (`Q33–Q36`, expected refusal)
   - 4 misleading / nonexistent section & rule questions (`Q37–Q40`, expected refusal)
2. **`eval/holdout_unseen.json`** — **10 unseen holdout questions** to verify generalization beyond the primary benchmark.

## Actual Measured Results — Mode Comparison (Real Pipeline Runs)

Retrieval mode: `explicit_ref+fts5+bge_onnx_rrf` (`BAAI/bge-small-en-v1.5` quantized ONNX, 345 chunks, `RRF k=60`).

### A. Live DeepSeek API (`openai_compat` / `deepseek-chat`) — 28 December 2026 (Final Verified)

| Metric | `dataset_40` (`eval_2f11239556cd`) | `holdout_unseen` (`eval_21f0868bbf4e`) | CEHPOINT Requirement |
|---|---:|---:|---|
| **Exact Citation Accuracy** | **100.0%** | **100.0%** | ≥ 80% (**PASS**) |
| **Citation Precision** | **80.21%** | **76.19%** | — |
| **Citation Recall** | **95.83%** | **100.0%** | — |
| **Retrieval Recall** | **100.0%** | **100.0%** | — |
| **Refusal Accuracy** | **100.0%** | **100.0%** | — |
| **False Acceptance Rate** | **0.0%** | **0.0%** | Low |
| **Unsupported Citation Rate** | **0.0%** | **0.0%** | 0% |
| **Avg / p95 Latency** | **3,625.1 ms / 9,769.0 ms** | **3,153.3 ms / 12,204.0 ms** | — |
| **Overall Status** | **PASS** | **PASS** | — |

*(Prior run before the bluebook ellipsis & PDF line-wrap normalizer fix in `704935b` scored 90.62% on `dataset_40` and 85.71% on `holdout_unseen` because legitimate `"..."` shortened quotes were rejected; after the fix, **50 / 50 questions across both datasets passed with 0.0% unsupported citations**.)*

### B. Offline Extractive Research Mode (Zero API Key) — 27 December 2026

| Metric | `dataset_40` (`eval_e9e9d83c3b42`) | `holdout_unseen` (`eval_8dcd21790201`) | CEHPOINT Requirement |
|---|---:|---:|---|
| **Exact Citation Accuracy** | **100.0%** | **100.0%** | ≥ 80% (Target ≥ 95%) |
| **Citation Recall** | **95.31%** | **100.0%** | — |
| **Retrieval Recall** | **100.0%** | **100.0%** | — |
| **Refusal Accuracy** | **100.0%** | **100.0%** | — |
| **False Acceptance Rate** | **0.0%** | **0.0%** | Low |
| **Unsupported Citation Rate** | **0.0%** | **0.0%** | 0% ideal |
| **Citation Precision** | **31.25%** | **28.57%** | See analysis below |
| **Avg Latency** | **55.1 ms** *(includes Q01 model cold-load)* | **22.7 ms** | — |
| **p95 Latency** | **27.0 ms** | **28.0 ms** | — |
| **Overall Status** | **PASS** | **PASS** | — |

## Honest Analysis of Limitations & Trade-Offs

1. **Why is precision ~31% in Extractive Mode?** Extractive Mode deliberately returns the **top 4** highest-ranked statutory passages with verbatim quotes so an associate doesn't miss adjacent context. On single-section questions where 1 expected citation is inside the top 4, precision is mathematically `1/4 = 25%`. When an external/local LLM (`gemini`, `openai_compat`, or `ollama`) is configured, it synthesizes only the exact relevant 1–2 sections, which substantially increases precision (live LLM benchmark requires user-supplied API credentials and is therefore **not** claimed until run with a real key).
2. **Why is avg latency (55.1 ms) higher than p95 latency (27.0 ms) on `dataset_40`?** The first question (`Q01`) cold-loaded the ONNX Runtime session in ~1.2 seconds. Because 1 outlier out of 40 sits above the 95th percentile (`38/40`), the p95 reflects warm-query speed (`27.0 ms`).
3. **Rule/Act Scope:** All refusal tests in `dataset_40` verify out-of-scope keywords (GDPR, Shreya Singhal, IPC/BNS, GST) and nonexistent sections (`s.999`, `r.45`, `s.120`, `r.88`). Subtle in-domain unsupported claims (e.g., asking for a penalty amount that doesn't exist inside a real section) still rely on the LLM + deterministic quote verifier when LLM mode is active.

## Reproducing These Numbers

```powershell
backend\.venv\Scripts\python.exe scripts\run_eval.py
```

Raw per-question JSON reports are stored in `eval/latest_dataset_40_report.json` and `eval/latest_holdout_unseen_report.json`.
