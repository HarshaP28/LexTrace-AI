"""Idempotent corpus bootstrap: initializes SQLite+FTS5 DB and ingests data/corpus/manifest.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

# pyrefly: ignore[missing-import]
from app.core.config import get_settings
# pyrefly: ignore[missing-import]
from app.core.errors import ConflictError
# pyrefly: ignore[missing-import]
from app.db.database import get_connection, init_db
# pyrefly: ignore[missing-import]
from app.ingestion.pipeline import IngestSpec, ingest_document


def bootstrap(reset: bool = False) -> None:
    settings = get_settings()
    if reset and settings.db_path.exists():
        settings.db_path.unlink()
        for suffix in ("-wal", "-shm"):
            p = Path(str(settings.db_path) + suffix)
            if p.exists():
                p.unlink()

    init_db(settings.db_path)
    manifest_path = settings.corpus_path / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    with get_connection(settings.db_path) as conn:
        for entry in manifest["documents"]:
            file_path = settings.corpus_path / entry["file"]
            spec = IngestSpec(
                short_code=entry["short_code"],
                title=entry["title"],
                doc_type=entry["doc_type"],
                issuer=entry["issuer"],
                version_label=entry["version_label"],
                applicability_status=entry["applicability_status"],
                file_path=file_path,
                source_url=entry.get("source_url"),
                publication_date=entry.get("publication_date"),
                effective_date=entry.get("effective_date"),
                amendment_notes=entry.get("amendment_notes"),
                file_mime=entry.get("file_mime", "application/pdf"),
            )
            try:
                res = ingest_document(conn, spec)
                # Apply per-rule applicability overrides (e.g., DPDP Rules 2025 phased commencement)
                overrides = entry.get("rule_applicability_overrides", {})
                if overrides:
                    for canonical_ref, (status, eff_date) in overrides.items():
                        conn.execute(
                            """
                            UPDATE sections
                            SET applicability_status = ?, effective_date = ?
                            WHERE doc_version_id = ? AND canonical_ref = ?
                            """,
                            (status, eff_date, res.doc_version_id, canonical_ref),
                        )
                print(
                    f"[INGESTED] {entry['short_code']}: status={res.parse_status}, "
                    f"pages={res.page_count}, sections={res.section_count}, "
                    f"chunks={res.chunk_count}, xrefs={res.cross_ref_count}, warnings={len(res.warnings)}"
                )
                for w in res.warnings:
                    print(f"    WARN: {w}")
            except ConflictError as exc:
                print(f"[SKIPPED]  {entry['short_code']}: {exc.message}")

        # Quick audit summary
        print("\n=== DATABASE AUDIT ===")
        rows = conn.execute(
            """
            SELECT d.short_code, v.parse_status, v.applicability_status,
                   COUNT(s.id) AS total_nodes,
                   SUM(CASE WHEN s.node_type IN ('section','rule') THEN 1 ELSE 0 END) AS units
            FROM documents d
            JOIN document_versions v ON v.document_id = d.id AND v.is_current = 1
            LEFT JOIN sections s ON s.doc_version_id = v.id
            GROUP BY d.short_code
            ORDER BY d.short_code
            """
        ).fetchall()
        for r in rows:
            print(
                f"  {r['short_code']:18s} | parse={r['parse_status']:8s} | "
                f"status={r['applicability_status']:20s} | nodes={r['total_nodes']:3d} | sec/rules={r['units']:3d}"
            )


if __name__ == "__main__":
    bootstrap(reset="--reset" in sys.argv)
