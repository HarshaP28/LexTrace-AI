"""CLI runner to execute the real LexTrace AI evaluation pipeline on dataset_40 and holdout_unseen."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

# pyrefly: ignore[missing-import]
from app.core.config import get_settings
# pyrefly: ignore[missing-import]
from app.db.database import get_connection, init_db
# pyrefly: ignore[missing-import]
from app.evaluation.runner import run_evaluation


def main() -> None:
    settings = get_settings()
    init_db(settings.db_path)
    targets = sys.argv[1:] if len(sys.argv) > 1 else ["dataset_40", "holdout_unseen"]
    with get_connection(settings.db_path) as conn:
        for name in targets:
            path = PROJECT_ROOT / "eval" / f"{name}.json"
            res = run_evaluation(conn, settings, path, dataset_name=name)
            print(f"\n===== {name} (REAL MEASURED RUN: {res['run_id']}) =====")
            for k in [
                "mode_used",
                "total_questions",
                "citation_accuracy",
                "citation_precision",
                "citation_recall",
                "retrieval_recall",
                "refusal_accuracy",
                "false_acceptance_rate",
                "unsupported_citation_rate",
                "avg_latency_ms",
                "p95_latency_ms",
                "passed",
            ]:
                print(f"  {k}: {res[k]}")
            fails = [r for r in res["results"] if r["citation_hit"] == 0 or r["refusal_match"] == 0]
            if fails:
                print("  MISSES:")
                for f in fails:
                    print(
                        f"    {f['question_id']} ({f['category']}): "
                        f"exp={f['expected_refs']} ref={f['expected_refusal']} | "
                        f"got={f['actual_refs']} ref={f['actual_refusal']} | {f['notes']}"
                    )
            out_file = PROJECT_ROOT / "eval" / f"latest_{name}_report.json"
            out_file.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"  Saved report: {out_file}")


if __name__ == "__main__":
    main()
