"""Bounded, schema-validated read-only research tools for the LexTrace orchestrator."""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

# pyrefly: ignore[missing-import]
from pydantic import BaseModel, Field

from app.retrieval.embeddings import EmbeddingService
from app.retrieval.fts_store import RetrievedSection, get_cross_references, get_section_by_id, lookup_exact_refs
from app.retrieval.hybrid import hybrid_retrieve
from app.retrieval.vector_store import VectorStore
from app.verification.citation_verifier import CandidateCitation, verify_citations
from app.verification.quote_matcher import normalize_for_match


class SearchCorpusArgs(BaseModel):
    query: str = Field(..., min_length=2, max_length=1500)
    top_k: int = Field(default=8, ge=1, le=20)


class RetrieveSectionArgs(BaseModel):
    section_id: str | None = None
    canonical_ref: str | None = None
    short_code: str | None = None


class RetrieveDocumentArgs(BaseModel):
    short_code: str = Field(..., min_length=2, max_length=60)


class ResolveCrossRefArgs(BaseModel):
    section_id: str = Field(..., min_length=3, max_length=80)


class CheckApplicabilityArgs(BaseModel):
    section_id: str = Field(..., min_length=3, max_length=80)


class VerifyCitationArgs(BaseModel):
    section_id: str
    claim_text: str
    quoted_text: str


class AssessSupportArgs(BaseModel):
    claim_text: str
    quoted_text: str


@dataclass
class ToolRecord:
    tool_name: str
    args_json: str
    result_summary: str
    duration_ms: int
    status: str  # ok | error | timeout


class ResearchToolchain:
    """Executes allowlisted, bounded read-only legal research tools with structured logs."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        request_id: str,
        vector_store: VectorStore | None = None,
        embedder: EmbeddingService | None = None,
        rrf_k: int = 60,
    ) -> None:
        self.conn = conn
        self.request_id = request_id
        self.vector_store = vector_store
        self.embedder = embedder
        self.rrf_k = rrf_k
        self.logs: list[ToolRecord] = []

    def _record(self, name: str, args: BaseModel, summary: str, start: float, status: str = "ok") -> None:
        self.logs.append(
            ToolRecord(
                tool_name=name,
                args_json=args.model_dump_json(),
                result_summary=summary[:400],
                duration_ms=int((time.perf_counter() - start) * 1000),
                status=status,
            )
        )

    def search_legal_corpus(self, raw_args: dict[str, Any]) -> tuple[list[RetrievedSection], dict[str, Any]]:
        t0 = time.perf_counter()
        args = SearchCorpusArgs.model_validate(raw_args)
        hits, diag = hybrid_retrieve(
            conn=self.conn,
            query=args.query,
            top_k=args.top_k,
            rrf_k=self.rrf_k,
            vector_store=self.vector_store,
            embedder=self.embedder,
        )
        self._record(
            "search_legal_corpus",
            args,
            f"mode={diag['retrieval_mode']}, returned={len(hits)}, explicit={diag['explicit_found_count']}, sem={diag['semantic_count']}",
            t0,
        )
        return hits, diag

    def retrieve_section(self, raw_args: dict[str, Any]) -> RetrievedSection | None:
        t0 = time.perf_counter()
        args = RetrieveSectionArgs.model_validate(raw_args)
        sec: RetrievedSection | None = None
        if args.section_id:
            sec = get_section_by_id(self.conn, args.section_id)
        elif args.canonical_ref:
            hits = lookup_exact_refs(
                self.conn,
                [args.canonical_ref],
                [args.short_code] if args.short_code else None,
            )
            sec = hits[0] if hits else None
        self._record(
            "retrieve_section",
            args,
            f"found={sec is not None}" + (f" ({sec.short_code} {sec.canonical_ref})" if sec else ""),
            t0,
        )
        return sec

    def retrieve_document(self, raw_args: dict[str, Any]) -> dict[str, Any] | None:
        t0 = time.perf_counter()
        args = RetrieveDocumentArgs.model_validate(raw_args)
        row = self.conn.execute(
            """
            SELECT d.short_code, d.title, d.doc_type, v.version_label, v.publication_date,
                   v.effective_date, v.applicability_status, v.amendment_notes, v.source_url, v.sha256_hash
            FROM documents d
            JOIN document_versions v ON v.document_id = d.id AND v.is_current = 1
            WHERE d.short_code = ?
            """,
            (args.short_code,),
        ).fetchone()
        self._record("retrieve_document", args, f"found={row is not None}", t0)
        return dict(row) if row else None

    def resolve_cross_reference(self, raw_args: dict[str, Any]) -> list[dict[str, str | None]]:
        t0 = time.perf_counter()
        args = ResolveCrossRefArgs.model_validate(raw_args)
        refs = get_cross_references(self.conn, args.section_id, limit=8)
        self._record("resolve_cross_reference", args, f"resolved={len(refs)}", t0)
        return refs

    def check_document_applicability(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        t0 = time.perf_counter()
        args = CheckApplicabilityArgs.model_validate(raw_args)
        row = self.conn.execute(
            """
            SELECT s.canonical_ref, s.applicability_status, s.effective_date,
                   d.short_code, v.version_label, v.amendment_notes
            FROM sections s
            JOIN document_versions v ON v.id = s.doc_version_id
            JOIN documents d ON d.id = v.document_id
            WHERE s.id = ?
            """,
            (args.section_id,),
        ).fetchone()
        if not row:
            self._record("check_document_applicability", args, "not_found", t0, status="error")
            return {"found": False}
        result = dict(row)
        result["found"] = True
        result["is_enforceable_now"] = row["applicability_status"] in {"ENACTED_COMMENCED"}
        self._record(
            "check_document_applicability",
            args,
            f"status={row['applicability_status']}, effective={row['effective_date']}",
            t0,
        )
        return result

    def verify_citation(self, raw_args: dict[str, Any], retrieved_ids: set[str]) -> dict[str, Any]:
        t0 = time.perf_counter()
        args = VerifyCitationArgs.model_validate(raw_args)
        verified = verify_citations(
            self.conn,
            [CandidateCitation(section_id=args.section_id, claim_text=args.claim_text, quoted_text=args.quoted_text)],
            retrieved_ids,
        )
        if not verified:
            self._record("verify_citation", args, "section_missing", t0, status="error")
            return {"status": "failed", "notes": "Cited section does not exist."}
        v = verified[0]
        self._record("verify_citation", args, f"status={v.verification_status}", t0)
        return {"status": v.verification_status, "notes": v.verifier_notes}

    def assess_evidence_support(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        """Lightweight lexical-entailment heuristic (explicitly disclosed as automated, not infallible)."""
        t0 = time.perf_counter()
        args = AssessSupportArgs.model_validate(raw_args)
        claim_words = {w.lower() for w in normalize_for_match(args.claim_text).split() if len(w) >= 4}
        quote_words = {w.lower() for w in normalize_for_match(args.quoted_text).split() if len(w) >= 4}
        if not claim_words:
            overlap = 0.0
        else:
            overlap = len(claim_words & quote_words) / len(claim_words)
        supported = overlap >= 0.25
        self._record("assess_evidence_support", args, f"lexical_overlap={overlap:.2f}, supported={supported}", t0)
        return {
            "supported": supported,
            "overlap_ratio": round(overlap, 3),
            "note": "Automated lexical support check (imperfect; human legal review recommended).",
        }

    def persist_logs(self, message_id: str | None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        for rec in self.logs:
            self.conn.execute(
                """
                INSERT INTO tool_logs (id, message_id, request_id, tool_name, args_json, result_summary, duration_ms, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"tl_{uuid.uuid4().hex[:12]}",
                    message_id,
                    self.request_id,
                    rec.tool_name,
                    rec.args_json,
                    rec.result_summary,
                    rec.duration_ms,
                    rec.status,
                    now,
                ),
            )
