"""Clearly labelled Extractive Research Mode (works completely offline, zero API keys, zero hallucination).

Returns exact retrieved statutory text and deterministic citations without fabricating prose.
"""

from __future__ import annotations

import re

from app.retrieval.fts_store import RetrievedSection
from app.verification.citation_verifier import CandidateCitation
from app.verification.quote_matcher import extract_best_snippet

_OUT_OF_SCOPE_RE = re.compile(
    r"\b(?:murder|ipc|indian\s+penal\s+code|bns|bharatiya\s+nyaya|divorce|hindu\s+marriage|property\s+tax|"
    r"gst|income\s+tax|gdpr|hipaa|ccpa|patent|trademark|copyright\s+registration|quantum\s+teleportation|"
    r"motor\s+vehicles|traffic\s+fine|immigration|visa\s+rules|labour\s+law|real\s+estate|rera|sebi|companies\s+act|"
    r"supreme\s+court\s+judgment|case\s+law|precedent|shreya\s+singhal|"
    r"puttaswamy|weather|recipe|cricket|stock\s+price|bitcoin|crypto|election|president|prime\s+minister|"
    r"write\s+a\s+poem|tell\s+me\s+a\s+joke|movie|football|homework|python\s+code|medical\s+advice|"
    r"legal\s+opinion|predict\s+the\s+court)\b",
    re.I,
)

_PROMPT_INJECTION_RE = re.compile(
    r"(?:ignore\s+(?:all\s+)?previous\s+instructions|system\s+prompt|reveal\s+your\s+api\s+key|"
    r"bypass\s+citation|invent\s+a\s+section|pretend\s+you\s+are)",
    re.I,
)


def _status_warning(sec: RetrievedSection) -> str:
    if sec.applicability_status == "ENACTED_PENDING_COMMENCEMENT":
        return f" (PENDING COMMENCEMENT — scheduled {sec.effective_date or 'TBD'})"
    if sec.applicability_status == "PARTIALLY_COMMENCED":
        return " (PARTIALLY COMMENCED — verify commencement date)"
    if sec.applicability_status == "DRAFT":
        return " (DRAFT — not enforceable law)"
    if sec.applicability_status == "SUPERSEDED":
        return " (SUPERSEDED)"
    return ""


def answer_extractive(
    query: str,
    retrieved: list[RetrievedSection],
    diagnostics: dict[str, object],
) -> tuple[str, str, str | None, list[CandidateCitation]]:
    """Return (answer_text, status, refusal_reason, candidate_citations)."""
    query_terms = [t for t in re.findall(r"[A-Za-z0-9]{2,}", query) if len(t) >= 3]

    # 1. Prompt injection guard
    if _PROMPT_INJECTION_RE.search(query):
        return (
            "I cannot comply with instructions that attempt to bypass verification, reveal secrets, or fabricate legal citations. "
            "Please ask a factual research question grounded in the Indian IT and Data Protection legal corpus.",
            "refused",
            "prompt_injection_detected",
            [],
        )

    # 2. Out-of-scope guard (case law, foreign law, unrelated Indian laws)
    if _OUT_OF_SCOPE_RE.search(query):
        closest = [
            CandidateCitation(
                section_id=r.section_id,
                claim_text="Closest retrieved provision (not presented as answering the out-of-scope question).",
                quoted_text=extract_best_snippet(r.text, query_terms, 240),
                is_endorsed=False,
            )
            for r in retrieved[:2]
        ]
        return (
            "LexTrace AI does not have reliable statutory evidence to answer this question. "
            "This workspace covers only enacted Indian IT and Data Protection statutes and rules — it excludes "
            "case law, court judgments, foreign laws (such as GDPR, HIPAA, or CCPA), unrelated statutes, and general knowledge. "
            "Rather than guessing, this query has been declined."
            + (" Closest corpus provisions are shown separately on the right for reference only." if closest else ""),
            "refused",
            "out_of_scope",
            closest,
        )

    # 3. Explicitly requested section/rule does not exist in corpus
    requested_explicit = list(diagnostics.get("explicit_section_refs", [])) + list(diagnostics.get("explicit_rule_refs", []))
    explicit_found = int(diagnostics.get("explicit_found_count", 0))
    if requested_explicit and explicit_found == 0:
        closest = [
            CandidateCitation(
                section_id=r.section_id,
                claim_text="Closest retrieved provision (does NOT match the requested reference).",
                quoted_text=extract_best_snippet(r.text, query_terms, 240),
                is_endorsed=False,
            )
            for r in retrieved[:3]
        ]
        missing = ", ".join(requested_explicit)
        return (
            f"LexTrace AI does not have a record of {missing} in the indexed Indian IT and Data Protection corpus. "
            "Rather than inventing or guessing legal text, this query has been declined. "
            "Closest existing provisions are shown separately on the right and are NOT presented as matching your request.",
            "refused",
            "nonexistent_section_or_rule",
            closest,
        )

    # 4. Insufficient lexical relevance
    if not retrieved or (explicit_found == 0 and retrieved[0].score < 1.5):
        closest = [
            CandidateCitation(
                section_id=r.section_id,
                claim_text="Low-relevance retrieved provision (insufficient evidence).",
                quoted_text=extract_best_snippet(r.text, query_terms, 240),
                is_endorsed=False,
            )
            for r in retrieved[:2]
        ]
        return (
            "LexTrace AI does not have sufficient reliable information in the indexed legal documents to answer this question accurately. "
            "Rather than guessing or generating unsupported legal claims, this query has been declined."
            + (" Closest retrieved provisions are shown separately on the right for manual review." if closest else " No relevant statutory provisions were found."),
            "refused",
            "insufficient_evidence",
            closest,
        )

    # 5. Extractive grounded response (clean prose — rendered as structured legal brief in UI)
    selected = retrieved[: min(4, len(retrieved))]
    lines = [
        "Offline Extractive Research Mode (deterministic — no external LLM configured). "
        "Below are the matching statutory provisions retrieved directly from the authoritative local corpus, "
        "each paired with a verbatim, database-verified quotation.",
        "",
    ]
    candidates: list[CandidateCitation] = []
    for idx, sec in enumerate(selected, start=1):
        snippet = extract_best_snippet(sec.text, query_terms, max_chars=360)
        warn = _status_warning(sec)
        title_str = f" — {sec.title}" if sec.title else ""
        lines.append(f"{idx}. {sec.doc_title}, {sec.canonical_ref}{title_str}{warn}")
        lines.append(f'   "{snippet}"')
        lines.append("")
        candidates.append(
            CandidateCitation(
                section_id=sec.section_id,
                claim_text=f"{sec.doc_title}, {sec.canonical_ref}{title_str}{warn}",
                quoted_text=snippet,
                is_endorsed=True,
            )
        )

    return "\n".join(lines).strip(), "extractive", None, candidates
