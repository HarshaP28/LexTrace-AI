"""Deterministic parser for explicit Indian statutory citations in user questions."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class ExplicitQueryRefs:
    section_refs: list[str] = field(default_factory=list)  # e.g., ["Section 43A", "Section 79"]
    rule_refs: list[str] = field(default_factory=list)     # e.g., ["Rule 3", "Rule 7"]
    doc_hints: list[str] = field(default_factory=list)     # e.g., ["IT_ACT_2000", "DPDP_RULES_2025"]
    has_nonexistent_risk: bool = False


_SECTION_MENTION_RE = re.compile(
    r"\b(?:sections?|sec\.?|s\.|u/s)\s*(\d{1,3}[A-Z]{0,2})(?:\(\d+\))?(?:\([a-z]+\))?\b",
    re.I,
)
_RULE_MENTION_RE = re.compile(
    r"\b(?:rules?|r\.)\s*(\d{1,2}[A-Z]?)(?:\(\d+\))?(?:\([a-z]+\))?\b",
    re.I,
)

_DOC_HINT_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(?:it\s+act|information\s+technology\s+act|2000\s+act|it\s+amendment\s+act)\b", re.I), "IT_ACT_2000"),
    (re.compile(r"\b(?:dpdp\s+rules|dpdpa\s+rules|data\s+protection\s+rules|2025\s+rules|gsr\s*846)\b", re.I), "DPDP_RULES_2025"),
    (re.compile(r"\b(?:dpdp\s+act|dpdp|dpdpa|digital\s+personal\s+data\s+protection\s+act)\b", re.I), "DPDP_ACT_2023"),
    (re.compile(r"\b(?:it\s+rules|intermediary\s+guidelines|intermediary\s+rules|ethics\s+code|2021\s+rules|gsr\s*139)\b", re.I), "IT_RULES_2021"),
]


def parse_explicit_refs(query: str) -> ExplicitQueryRefs:
    refs = ExplicitQueryRefs()
    seen_sec: set[str] = set()
    for m in _SECTION_MENTION_RE.finditer(query):
        num = m.group(1).upper()
        canon = f"Section {num}"
        if canon not in seen_sec:
            seen_sec.add(canon)
            refs.section_refs.append(canon)

    seen_rule: set[str] = set()
    for m in _RULE_MENTION_RE.finditer(query):
        num = m.group(1).upper()
        canon = f"Rule {num}"
        if canon not in seen_rule:
            seen_rule.add(canon)
            refs.rule_refs.append(canon)

    seen_doc: set[str] = set()
    for pat, code in _DOC_HINT_PATTERNS:
        if pat.search(query) and code not in seen_doc:
            # Avoid matching "DPDP_ACT_2023" if query specifically says "DPDP Rules" and not "DPDP Act"
            if code == "DPDP_ACT_2023" and "DPDP_RULES_2025" in seen_doc and not re.search(r"dpdp\s+act|dpdpa|protection\s+act", query, re.I):
                continue
            seen_doc.add(code)
            refs.doc_hints.append(code)

    return refs
