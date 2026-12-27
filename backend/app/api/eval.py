"""Evaluation Dashboard API: execute real benchmark runs & inspect historical results."""

from __future__ import annotations

import json
from pathlib import Path

# pyrefly: ignore[missing-import]
from fastapi import APIRouter, Depends

from app.core.config import PROJECT_ROOT, get_settings
from app.core.errors import NotFoundError
from app.db.database import get_connection
from app.evaluation.runner import run_evaluation
from app.security.auth import AuthUser, get_current_user, require_csrf

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


@router.get("/runs")
def list_eval_runs(_user: AuthUser = Depends(get_current_user)) -> dict[str, object]:
    settings = get_settings()
    with get_connection(settings.db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT 20"
        ).fetchall()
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


@router.post("/run")
def execute_eval_run(
    dataset: str = "dataset_40",
    _user: AuthUser = Depends(require_csrf),
) -> dict[str, object]:
    settings = get_settings()
    allowed = {
        "dataset_40": PROJECT_ROOT / "eval" / "dataset_40.json",
        "holdout_unseen": PROJECT_ROOT / "eval" / "holdout_unseen.json",
    }
    path: Path | None = allowed.get(dataset)
    if path is None or not path.exists():
        raise NotFoundError(f"Evaluation dataset '{dataset}' not found.")
    with get_connection(settings.db_path) as conn:
        return run_evaluation(conn, settings, dataset_path=path, dataset_name=dataset)
