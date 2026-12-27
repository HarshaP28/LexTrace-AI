"""End-to-end document ingestion pipeline:
validate -> SHA-256 dedup -> preserve original -> parse hierarchy -> chunk -> link x-refs -> index FTS5.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.core.errors import ConflictError
from app.ingestion.chunker import chunk_section
from app.ingestion.html_parser import extract_html
from app.ingestion.pdf_parser import extract_pdf
from app.ingestion.section_parser import parse_hierarchy
from app.ingestion.validators import compute_sha256, sanitize_filename


@dataclass
class IngestSpec:
    short_code: str
    title: str
    doc_type: str  # act | rules | amendment | notification | uploaded
    issuer: str
    version_label: str
    applicability_status: str
    file_path: Path
    source_url: str | None = None
    publication_date: str | None = None
    effective_date: str | None = None
    amendment_notes: str | None = None
    file_mime: str = "application/pdf"
    uploaded_by: str | None = None
    jurisdiction: str = "India"
    copy_into_dir: Path | None = None


@dataclass
class IngestResult:
    document_id: str
    doc_version_id: str
    sha256_hash: str
    page_count: int
    section_count: int
    chunk_count: int
    cross_ref_count: int
    parse_status: str
    warnings: list[str]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ingest_document(conn: sqlite3.Connection, spec: IngestSpec) -> IngestResult:
    """Ingest a legal document atomically inside an existing SQLite connection."""
    data = spec.file_path.read_bytes()
    sha = compute_sha256(data)

    # Deduplication check via SHA-256
    existing = conn.execute(
        "SELECT id, document_id FROM document_versions WHERE sha256_hash = ?", (sha,)
    ).fetchone()
    if existing:
        raise ConflictError(
            f"Identical document already exists (SHA-256: {sha[:12]}..., version_id: {existing['id']})."
        )

    # Preserve original copy if requested (e.g., for user uploads)
    stored_path = spec.file_path
    safe_name = sanitize_filename(spec.file_path.name)
    if spec.copy_into_dir is not None:
        spec.copy_into_dir.mkdir(parents=True, exist_ok=True)
        stored_path = spec.copy_into_dir / f"{sha[:12]}_{safe_name}"
        stored_path.write_bytes(data)

    # Extract raw text
    if spec.file_mime == "text/html" or stored_path.suffix.lower() in {".html", ".htm"}:
        extraction = extract_html(stored_path)
    else:
        extraction = extract_pdf(stored_path)

    # Parse statutory hierarchy
    parsed_nodes, warnings = parse_hierarchy(
        extraction=extraction,
        doc_type=spec.doc_type,
        short_code=spec.short_code,
        default_title=spec.title,
    )

    readable_text = sum(len(n.text) for n in parsed_nodes)
    unit_nodes = [n for n in parsed_nodes if n.node_type in {"section", "rule"}]
    if readable_text < 50:
        parse_status = "failed"
    elif warnings and not unit_nodes:
        parse_status = "partial"
    elif any("scanned" in w.lower() or "little/no selectable text" in w.lower() for w in warnings):
        parse_status = "partial"
    else:
        parse_status = "parsed"

    now = _utc_now()
    # Upsert logical document
    doc_row = conn.execute(
        "SELECT id FROM documents WHERE short_code = ?", (spec.short_code,)
    ).fetchone()
    if doc_row:
        document_id = doc_row["id"]
        # Mark prior versions non-current when a newer version is ingested
        conn.execute(
            "UPDATE document_versions SET is_current = 0 WHERE document_id = ?",
            (document_id,),
        )
    else:
        document_id = f"doc_{uuid.uuid4().hex[:12]}"
        conn.execute(
            """
            INSERT INTO documents (id, short_code, title, doc_type, jurisdiction, issuer, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (document_id, spec.short_code, spec.title, spec.doc_type, spec.jurisdiction, spec.issuer, now),
        )

    doc_version_id = f"ver_{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO document_versions (
            id, document_id, version_label, source_url, publication_date, effective_date,
            applicability_status, amendment_notes, file_name, file_path, file_mime,
            file_size_bytes, sha256_hash, page_count, is_current, parse_status,
            parse_warnings_json, uploaded_by, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
        """,
        (
            doc_version_id,
            document_id,
            spec.version_label,
            spec.source_url,
            spec.publication_date,
            spec.effective_date,
            spec.applicability_status,
            spec.amendment_notes,
            safe_name,
            str(stored_path),
            spec.file_mime,
            len(data),
            sha,
            extraction.page_count,
            parse_status,
            json.dumps(warnings, ensure_ascii=False),
            spec.uploaded_by,
            now,
        ),
    )

    # Insert sections & map sort_order -> section_id for hierarchy links
    sort_to_id: dict[int, str] = {}
    ref_to_id: dict[str, str] = {}
    chunk_count = 0
    pending_xrefs: list[tuple[str, str, str]] = []

    for node in parsed_nodes:
        section_id = f"sec_{uuid.uuid4().hex[:14]}"
        sort_to_id[node.sort_order] = section_id
        parent_id = sort_to_id.get(node.parent_sort_order) if node.parent_sort_order is not None else None
        ref_to_id[node.canonical_ref.lower()] = section_id

        conn.execute(
            """
            INSERT INTO sections (
                id, doc_version_id, parent_id, node_type, label, canonical_ref,
                title, text, page_start, page_end, sort_order, applicability_status, effective_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                section_id,
                doc_version_id,
                parent_id,
                node.node_type,
                node.label,
                node.canonical_ref,
                node.title,
                node.text,
                node.page_start,
                node.page_end,
                node.sort_order,
                spec.applicability_status,
                spec.effective_date,
            ),
        )

        # Index searchable units into FTS5
        if node.text.strip():
            conn.execute(
                """
                INSERT INTO sections_fts (
                    section_id, doc_version_id, short_code, doc_title, canonical_ref, title, text
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    section_id,
                    doc_version_id,
                    spec.short_code,
                    spec.title,
                    node.canonical_ref,
                    node.title,
                    node.text,
                ),
            )

        # Section-boundary-preserving chunks
        header = f"[{spec.short_code}] {node.canonical_ref}: {node.title}".strip()
        for ch in chunk_section(header_prefix=header, body=node.text):
            chunk_id = f"chk_{uuid.uuid4().hex[:14]}"
            conn.execute(
                """
                INSERT INTO chunks (id, section_id, doc_version_id, chunk_index, text, token_count_est, embedding_row)
                VALUES (?, ?, ?, ?, ?, ?, NULL)
                """,
                (chunk_id, section_id, doc_version_id, ch.chunk_index, ch.text, ch.token_count_est),
            )
            chunk_count += 1

        for target_ref, raw_mention in node.cross_refs:
            pending_xrefs.append((section_id, target_ref, raw_mention))

    # Resolve internal cross-references within this version
    for src_id, target_ref, raw_mention in pending_xrefs:
        target_id = ref_to_id.get(target_ref.lower())
        conn.execute(
            """
            INSERT INTO cross_references (id, source_section_id, target_doc_code, target_ref, target_section_id, raw_mention)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                f"xr_{uuid.uuid4().hex[:14]}",
                src_id,
                spec.short_code if target_id else None,
                target_ref,
                target_id,
                raw_mention,
            ),
        )

    return IngestResult(
        document_id=document_id,
        doc_version_id=doc_version_id,
        sha256_hash=sha,
        page_count=extraction.page_count,
        section_count=len(parsed_nodes),
        chunk_count=chunk_count,
        cross_ref_count=len(pending_xrefs),
        parse_status=parse_status,
        warnings=warnings,
    )
