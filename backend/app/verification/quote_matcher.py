"""Deterministic quotation verification against stored statutory section text."""

from __future__ import annotations

import re


def normalize_for_match(text: str) -> str:
    """Normalize whitespace, curly quotes, and dashes without altering legal words or numbers."""
    s = text.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u2014", "-").replace("\u2013", "-")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def verify_quote(quote: str, source_text: str) -> tuple[str, str]:
    """Return (verification_status, notes) deterministically."""
    q = quote.strip()
    if not q:
        return "failed", "Empty quotation cannot be verified."
    if q in source_text:
        return "verified_exact", "Exact character-for-character match in stored statutory text."
    nq = normalize_for_match(q)
    ns = normalize_for_match(source_text)
    if nq and nq in ns:
        return "verified_normalized", "Matched after whitespace/punctuation normalization."
    return "failed", "Quoted text was not found in the cited statutory section."


def extract_best_snippet(source_text: str, query_terms: list[str], max_chars: int = 320) -> str:
    """Extract a verbatim contiguous substring from source_text centered on query terms."""
    clean = source_text.strip()
    if len(clean) <= max_chars:
        return clean

    lower = clean.lower()
    best_pos = 0
    best_score = -1
    for term in query_terms:
        t = term.lower()
        if len(t) < 3:
            continue
        pos = lower.find(t)
        if pos != -1:
            window = lower[max(0, pos - 120) : pos + 200]
            score = sum(1 for qt in query_terms if len(qt) >= 3 and qt.lower() in window)
            if score > best_score:
                best_score = score
                best_pos = max(0, pos - 90)

    snippet = clean[best_pos : best_pos + max_chars]
    # Trim to clean word boundaries WITHOUT modifying interior text (keeps exact substring!)
    if best_pos > 0:
        sp = snippet.find(" ")
        if 0 < sp < 40:
            snippet = snippet[sp + 1 :]
    if best_pos + max_chars < len(clean):
        sp = snippet.rfind(" ")
        if sp > len(snippet) - 50:
            snippet = snippet[:sp]
    return snippet.strip()
