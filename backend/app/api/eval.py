"""Evaluation Dashboard API: synchronous endpoint + non-blocking background jobs with live progress."""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends

from app.core.config import PROJECT_ROOT, get_settings
from app.core.errors import LexTraceError, NotFoundError
from app.db.database import get_connection
from app.evaluation.runner import run_evaluation
from app.security.auth import AuthUser, get_current_user, require_csrf

logger = logging.getLogger("lextrace.eval.api")
router = APIRouter(prefix="/api/eval", tags=["evaluation"])

_ALLOWED_DATASETS: dict[str, Path] = {
    "dataset_40": PROJECT_ROOT / "eval" / "dataset_40.json",
    "holdout_unseen": PROJECT_ROOT / "eval" / "holdout_unseen.json",
}

_JOBS_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}


def _prune_old_jobs() -> None:
    cutoff = time.time() - 1800  # keep completed jobs for 30 minutes
    stale = [jid for jid, info in _JOBS.items() if info.get("created_ts", 0) < cutoff and info.get("status") != "running"]
    for jid in stale:
        _JOBS.pop(jid, None)


def _resolve_dataset(dataset: str) -> Path:
    path = _ALLOWED_DATASETS.get(dataset)
    if path is None or not path.exists():
        raise NotFoundError(f"Evaluation dataset '{dataset}' not found.")
    return path


def _run_job_thread(job_id: str, dataset: str, path: Path) -> None:
    settings = get_settings()

    def on_progress(done: int, total: int, qid: str, elapsed_s: float) -> None:
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if job:
                job["completed"] = done
                job["total"] = total
                job["current_question_id"] = qid
                job["elapsed_seconds"] = round(elapsed_s, 1)

    try:
        with get_connection(settings.db_path) as conn:
            result = run_evaluation(
                conn,
                settings,
                dataset_path=path,
                dataset_name=dataset,
                progress_cb=on_progress,
            )
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if job:
                job["status"] = "completed"
                job["completed"] = result["total_questions"]
                job["total"] = result["total_questions"]
                job["result"] = result
    except Exception as exc:
        logger.error("Background evaluation job failed", exc_info=exc)
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if job:
                job["status"] = "failed"
                job["error"] = f"Evaluation failed: {exc}"


@router.get("/runs")
def list_eval_runs(_user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        rows = conn.execute("SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT 20").fetchall()
    return {"runs": [{**dict(r), "passed": bool(r["passed"])} for r in rows]}


@router.get("/runs/{run_id}")
def get_eval_run(run_id: str, _user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        run = conn.execute("SELECT * FROM eval_runs WHERE id = ?", (run_id,)).fetchone()
        if not run:
            raise NotFoundError("Evaluation run not found.")
        res = conn.execute(
            "SELECT * FROM eval_results WHERE run_id = ? ORDER BY question_id ASC", (run_id,)
        ).fetchall()
    results_out = []
    for r in res:
        d = dict(r)
        d["expected_refs"] = json.loads(d.pop("expected_refs_json"))
        d["actual_refs"] = json.loads(d.pop("actual_refs_json"))
        d["retrieved_refs"] = json.loads(d.pop("retrieved_refs_json"))
        d["expected_refusal"] = bool(d["expected_refusal"])
        d["actual_refusal"] = bool(d["actual_refusal"])
        results_out.append(d)
    return {"run": {**dict(run), "passed": bool(run["passed"])}, "results": results_out}


@router.post("/start", status_code=202)
def start_eval_job(
    dataset: str = "dataset_40",
    _user: AuthUser = Depends(require_csrf),
) -> dict[str, object]:
    """Start a real benchmark run in the background (avoids proxy/Render HTTP timeouts)."""
    path = _resolve_dataset(dataset)
    try:
        total = len(json.loads(path.read_text(encoding="utf-8"))["questions"])
    except Exception as exc:
        raise LexTraceError(f"Could not read dataset '{dataset}': {exc}", status_code=500, code="dataset_error") from exc

    job_id = f"job_{uuid.uuid4().hex[:12]}"
    with _JOBS_LOCK:
        _prune_old_jobs()
        _JOBS[job_id] = {
            "job_id": job_id,
            "dataset": dataset,
            "status": "running",
            "completed": 0,
            "total": total,
            "current_question_id": None,
            "elapsed_seconds": 0.0,
            "error": None,
            "result": None,
            "created_ts": time.time(),
        }

    thread = threading.Thread(target=_run_job_thread, args=(job_id, dataset, path), daemon=True)
    thread.start()
    return {
        "job_id": job_id,
        "dataset": dataset,
        "status": "running",
        "completed": 0,
        "total": total,
    }


@router.get("/jobs/{job_id}")
def get_eval_job(job_id: str, _user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise NotFoundError("Evaluation job not found or expired.")
        return {k: v for k, v in job.items() if k != "created_ts"}


@router.post("/run")
def execute_eval_run(
    dataset: str = "dataset_40",
    _user: AuthUser = Depends(require_csrf),
) -> dict[str, object]:
    """Synchronous benchmark endpoint kept for scripts/tests."""
    settings = get_settings()
    path = _resolve_dataset(dataset)
    with get_connection(settings.db_path) as conn:
        return run_evaluation(conn, settings, dataset_path=path, dataset_name=dataset)
