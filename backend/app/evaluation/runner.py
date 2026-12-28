"""Live Evaluation Runner & Honest Metric Computation (no hardcoded scores, no question-ID shortcuts).

Supports live progress callbacks and per-question fault isolation so a transient LLM error
never crashes an entire 40-question benchmark run.
"""

from __future__ import annotations

import json
import logging
import math
import sqlite3
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.agents.orchestrator import run_research
from app.core.config import Settings

logger = logging.getLogger("lextrace.eval")

ProgressCallback = Callable[[int, int, str, float], None]


def _norm_ref(short_code: str, canonical_ref: str) -> str:
    return f"{short_code.strip().lower()}:{canonical_ref.strip().lower()}"


def _percentile(values: list[int], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, math.ceil((p / 100.0) * len(s)) - 1))
    return float(s[idx])


def run_evaluation(
    conn: sqlite3.Connection,
    settings: Settings,
    dataset_path: Path,
    dataset_name: str = "dataset_40",
    progress_cb: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Execute the REAL research pipeline against every question and persist measured metrics."""
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    questions: list[dict[str, Any]] = payload["questions"]
    total_q = len(questions)

    run_id = f"eval_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc).isoformat()
    t_run_start = time.perf_counter()

    total_answerable = 0
    total_refusal_expected = 0
    citation_hits = 0
    retrieval_hits = 0
    refusal_matches = 0
    false_acceptances = 0
    total_endorsed_citations = 0
    total_unsupported_citations = 0
    precision_scores: list[float] = []
    recall_scores: list[float] = []
    latencies: list[int] = []
    per_question: list[dict[str, Any]] = []
    mode_counts: dict[str, int] = {}
    fallback_count = 0
    model_name: str | None = None

    for idx, q in enumerate(questions, start=1):
        qid = q["id"]
        qtext = q["question"]
        category = q["category"]
        expected_refs_raw: list[str] = q.get("expected_refs", [])
        expected_set = {r.strip().lower() for r in expected_refs_raw}
        expected_refusal = bool(q.get("expected_refusal", False))

        req_id = f"evalreq_{uuid.uuid4().hex[:10]}"
        t_q = time.perf_counter()
        try:
            outcome = run_research(
                conn=conn,
                settings=settings,
                question=qtext,
                request_id=req_id,
                top_k=settings.retrieval_top_k,
            )
            mode_counts[outcome.mode_used] = mode_counts.get(outcome.mode_used, 0) + 1
            if outcome.model_name:
                model_name = outcome.model_name
            if outcome.retrieval_diagnostics.get("llm_fallback_reason"):
                fallback_count += 1

            latency_ms = outcome.latency_ms
            actual_refusal = outcome.status == "refused"
            endorsed = [c for c in outcome.citations if c.is_endorsed]
            actual_refs_set = {_norm_ref(c.short_code, c.canonical_ref) for c in endorsed}
            actual_refs_display = sorted({f"{c.short_code}:{c.canonical_ref}" for c in endorsed})
            all_returned_refs = {_norm_ref(c.short_code, c.canonical_ref) for c in outcome.citations}
            unsupported_count = sum(
                1 for c in endorsed if c.verification_status not in {"verified_exact", "verified_normalized"}
            )
            answer_preview = outcome.answer[:280]
            refusal_reason = outcome.refusal_reason
            fallback_note = (
                f" [fallback: {outcome.retrieval_diagnostics['llm_fallback_reason']}]"
                if outcome.retrieval_diagnostics.get("llm_fallback_reason")
                else ""
            )
        except Exception as exc:
            logger.error("Evaluation question failed", extra={"extra_fields": {"qid": qid, "error": str(exc)}})
            latency_ms = int((time.perf_counter() - t_q) * 1000)
            actual_refusal = True
            endorsed = []
            actual_refs_set = set()
            actual_refs_display = []
            all_returned_refs = set()
            unsupported_count = 0
            answer_preview = f"Pipeline error on {qid}: {exc}"
            refusal_reason = "pipeline_error"
            fallback_note = f" [pipeline_error: {exc}]"

        latencies.append(latency_ms)
        total_endorsed_citations += len(endorsed)
        total_unsupported_citations += unsupported_count

        refusal_match = 1 if actual_refusal == expected_refusal else 0
        if refusal_match:
            refusal_matches += 1

        if expected_refusal:
            total_refusal_expected += 1
            if not actual_refusal:
                false_acceptances += 1
            c_hit = refusal_match
            r_hit = refusal_match
            notes = (
                f"Correctly refused ({refusal_reason}).{fallback_note}"
                if actual_refusal
                else f"FALSE ACCEPTANCE (expected refusal).{fallback_note}"
            )
        else:
            total_answerable += 1
            matched = expected_set & actual_refs_set
            matched_ret = expected_set & all_returned_refs
            c_hit = 1 if (not actual_refusal and bool(matched)) else 0
            r_hit = 1 if bool(matched_ret) else 0
            if c_hit:
                citation_hits += 1
            if r_hit:
                retrieval_hits += 1
            prec = (len(matched) / len(actual_refs_set)) if actual_refs_set else 0.0
            rec = (len(matched) / len(expected_set)) if expected_set else 0.0
            precision_scores.append(prec)
            recall_scores.append(rec)
            notes = (
                f"Matched {len(matched)}/{len(expected_set)} expected citation(s).{fallback_note}"
                if not actual_refusal
                else f"Unexpected refusal ({refusal_reason}).{fallback_note}"
            )

        per_question.append(
            {
                "question_id": qid,
                "question_text": qtext,
                "category": category,
                "expected_refs": expected_refs_raw,
                "expected_refusal": expected_refusal,
                "actual_refs": actual_refs_display,
                "actual_refusal": actual_refusal,
                "retrieved_refs": sorted({f"{c.short_code}:{c.canonical_ref}" for c in outcome.citations})
                if refusal_reason != "pipeline_error"
                else [],
                "citation_hit": c_hit,
                "retrieval_hit": r_hit,
                "refusal_match": refusal_match,
                "unsupported_count": unsupported_count,
                "latency_ms": latency_ms,
                "answer_preview": answer_preview,
                "notes": notes,
            }
        )

        if progress_cb is not None:
            progress_cb(idx, total_q, qid, time.perf_counter() - t_run_start)

    # Honest reporting of actual dominant mode used during the run
    if mode_counts:
        mode_used = max(mode_counts.items(), key=lambda kv: kv[1])[0]
        if fallback_count > 0 and mode_used != "extractive":
            mode_used = f"{mode_used} ({fallback_count} fallback)"
    else:
        mode_used = settings.llm_provider

    citation_accuracy = (citation_hits / total_answerable * 100.0) if total_answerable else 0.0
    citation_precision = (sum(precision_scores) / len(precision_scores) * 100.0) if precision_scores else 0.0
    citation_recall = (sum(recall_scores) / len(recall_scores) * 100.0) if recall_scores else 0.0
    retrieval_recall = (retrieval_hits / total_answerable * 100.0) if total_answerable else 0.0
    refusal_accuracy = (refusal_matches / total_q * 100.0) if total_q else 0.0
    false_acceptance_rate = (false_acceptances / total_refusal_expected * 100.0) if total_refusal_expected else 0.0
    unsupported_rate = (
        (total_unsupported_citations / total_endorsed_citations * 100.0) if total_endorsed_citations else 0.0
    )
    avg_lat = (sum(latencies) / len(latencies)) if latencies else 0.0
    p95_lat = _percentile(latencies, 95.0)
    passed = 1 if (citation_accuracy >= 80.0 and unsupported_rate == 0.0) else 0

    conn.execute(
        """
        INSERT INTO eval_runs (
            id, dataset_name, mode_used, model_name, total_questions,
            citation_accuracy, citation_precision, citation_recall, retrieval_recall,
            refusal_accuracy, false_acceptance_rate, unsupported_citation_rate,
            avg_latency_ms, p95_latency_ms, passed, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            dataset_name,
            mode_used,
            model_name,
            total_q,
            round(citation_accuracy, 2),
            round(citation_precision, 2),
            round(citation_recall, 2),
            round(retrieval_recall, 2),
            round(refusal_accuracy, 2),
            round(false_acceptance_rate, 2),
            round(unsupported_rate, 2),
            round(avg_lat, 1),
            round(p95_lat, 1),
            passed,
            now,
        ),
    )

    for item in per_question:
        conn.execute(
            """
            INSERT INTO eval_results (
                id, run_id, question_id, question_text, category,
                expected_refs_json, expected_refusal, actual_refs_json, actual_refusal,
                retrieved_refs_json, citation_hit, retrieval_hit, refusal_match,
                unsupported_count, latency_ms, answer_preview, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"evr_{uuid.uuid4().hex[:12]}",
                run_id,
                item["question_id"],
                item["question_text"],
                item["category"],
                json.dumps(item["expected_refs"]),
                1 if item["expected_refusal"] else 0,
                json.dumps(item["actual_refs"]),
                1 if item["actual_refusal"] else 0,
                json.dumps(item["retrieved_refs"]),
                item["citation_hit"],
                item["retrieval_hit"],
                item["refusal_match"],
                item["unsupported_count"],
                item["latency_ms"],
                item["answer_preview"],
                item["notes"],
            ),
        )

    return {
        "run_id": run_id,
        "dataset_name": dataset_name,
        "mode_used": mode_used,
        "model_name": model_name,
        "total_questions": total_q,
        "citation_accuracy": round(citation_accuracy, 2),
        "citation_precision": round(citation_precision, 2),
        "citation_recall": round(citation_recall, 2),
        "retrieval_recall": round(retrieval_recall, 2),
        "refusal_accuracy": round(refusal_accuracy, 2),
        "false_acceptance_rate": round(false_acceptance_rate, 2),
        "unsupported_citation_rate": round(unsupported_rate, 2),
        "avg_latency_ms": round(avg_lat, 1),
        "p95_latency_ms": round(p95_lat, 1),
        "passed": bool(passed),
        "created_at": now,
        "results": per_question,
    }
