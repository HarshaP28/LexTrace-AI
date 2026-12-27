"""Deterministic citation verification engine.

Verifies:
1. Cited document & section exist in SQLite.
2. Cited section belongs to the retrieved evidence set for this query.
3. Verbatim quotation matches the stored statutory text.
4. Applicability status warnings (never misrepresent pending/draft rules as enforceable).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from app.verification.quote_matcher import verify_quote


@dataclass
class CandidateCitation:
    section_id: str
    claim_text: str
    quoted_text: str
    is_endorsed: bool = True


@dataclass
class VerifiedCitation:
    section_id: str
    short_code: str
    doc_title: str
    canonical_ref: str
    title: str
    claim_text: str
    quoted_text: str
    page_start: int | None
    page_end: int | None
    source_url: str | None
    applicability_status: str
    effective_date: str | None
    verification_status: str  # verified_exact | verified_normalized | failed | closest_unendorsed
    verifier_notes: str
    is_endorsed: bool


def verify_citations(
    conn: sqlite3.Connection,
    candidates: list[CandidateCitation],
    retrieved_ids: set[str],
) -> list[VerifiedCitation]:
    verified: list[VerifiedCitation] = []
    for c in candidates:
        row = conn.execute(
            """
            SELECT s.id, s.canonical_ref, s.title, s.text, s.page_start, s.page_end,
                   s.applicability_status, s.effective_date,
                   d.short_code, d.title AS doc_title, v.source_url
            FROM sections s
            JOIN document_versions v ON v.id = s.doc_version_id
            JOIN documents d ON d.id = v.document_id
            WHERE s.id = ?
            """,
            (c.section_id,),
        ).fetchone()

        if not row:
            # Never fabricate metadata for missing sections
            continue

        if c.section_id not in retrieved_ids:
            status = "failed"
            notes = "Citation does not belong to the retrieved evidence set for this query."
        elif not c.is_endorsed:
            q_status, q_note = verify_quote(c.quoted_text, row["text"])
            status = "closest_unendorsed" if q_status.startswith("verified") else "failed"
            notes = f"Closest retrieved provision (NOT endorsed as supporting the claim). {q_note}"
        else:
            status, notes = verify_quote(c.quoted_text, row["text"])
            if row["applicability_status"] == "ENACTED_PENDING_COMMENCEMENT":
                notes += f" [Applicability notice: Enacted, pending commencement (scheduled {row['effective_date'] or 'to be notified'}).]"
            elif row["applicability_status"] == "PARTIALLY_COMMENCED":
                notes += " [Applicability notice: Verify per-provision commencement notification.]"
            elif row["applicability_status"] == "DRAFT":
                notes += " [Applicability notice: DRAFT provision — not enforceable law.]"
            elif row["applicability_status"] == "SUPERSEDED":
                notes += " [Applicability notice: SUPERSEDED version.]"

        verified.append(
            VerifiedCitation(
                section_id=row["id"],
                short_code=row["short_code"],
                doc_title=row["doc_title"],
                canonical_ref=row["canonical_ref"],
                title=row["title"],
                claim_text=c.claim_text,
                quoted_text=c.quoted_text,
                page_start=row["page_start"],
                page_end=row["page_end"],
                source_url=row["source_url"],
                applicability_status=row["applicability_status"],
                effective_date=row["effective_date"],
                verification_status=status,
                verifier_notes=notes,
                is_endorsed=c.is_endorsed,
            )
        )
    return verified
