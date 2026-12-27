"""Hierarchical parser for Indian statutes & rules (Parts, Chapters, Sections, Rules, Schedules)
and cross-reference extractor.

Handles:
- Akoma Ntoso HTML statutes (e.g., IT Act, 2000 consolidated)
- Indian Parliament Gazette Act PDFs (e.g., DPDP Act, 2023: "8. (1) A Data Fiduciary...")
- Indian Gazette Rules PDFs (e.g., IT Rules, 2021 & DPDP Rules, 2025: "3. (1) ...", "17.Appointment...")
- Multi-line wrapped headings & hyphenated titles (Non-observance, Self-regulating, Inter-Departmental)
- Bilingual Hindi/English Gazette PDFs (preserves raw PDF; flags skipped Devanagari lines)

Treats all document text as untrusted data and never silently discards extraction limitations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.ingestion.pdf_parser import ExtractionResult

_CHAPTER_RE = re.compile(r"^\s*(CHAPTER\s+[IVXLCDM]+[A-Z]?)\b[\s.\-—–:]*?(.*)$")
_PART_RE = re.compile(r"^\s*(PART\s+[IVXLCDM]+[A-Z]?)\b[\s.\-—–:]*?(.*)$")
_SCHEDULE_RE = re.compile(
    r"^\s*((?:THE\s+)?(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|\d+(?:ST|ND|RD|TH))\s+SCHEDULE|SCHEDULE\s+[IVX\d]+)\b[\s.\-—–:]*?(.*)$",
    re.I,
)
# Matches:
#   "43A. Compensation for failure to protect data. - ..."
#   "17.Appointment of Chairperson and other Members.— ..."
#   "3.         (1) Due diligence by an intermediary: ..."
#   "8. (1) A Data Fiduciary shall..."
_UNIT_START_RE = re.compile(r"^\s*(?:(?:Section|Rule)\s+)?(\d{1,3}[A-Z]{0,2})\.\s*(.+)$")

# Splits a heading from body text on Gazette separators (em-dash, en-dash, ".-", or ":")
# Does NOT split on intra-word hyphens like "Self-regulating" or "Non-observance"!
_HEADING_SEP_RE = re.compile(r"\s*(?:\.—|\.–|\.\s*-\s+|\s+—\s*|\s+–\s*|—|–|:\s+)")

_XREF_RE = re.compile(
    r"\b(sections?|rules?|sub-sections?|clauses?)\s+(\d{1,3}[A-Z]{0,2}(?:\(\d+\))?(?:\([a-z]+\))?)",
    re.I,
)

_GAZETTE_NOISE_RE = re.compile(
    r"^\s*(?:THE\s+GAZETTE\s+OF\s+INDIA|EXTRAORDINARY|PART\s+II\s*[—–\-]\s*Section|\[\s*PART\s+II|SEC\.\s*\d+|CG-DL-E-\d+|\d+\s*$)",
    re.I,
)

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


@dataclass
class ParsedSection:
    node_type: str  # preamble, part, chapter, section, rule, schedule, document_body
    label: str
    canonical_ref: str
    title: str
    text: str
    page_start: int | None
    page_end: int | None
    sort_order: int
    parent_sort_order: int | None = None
    cross_refs: list[tuple[str, str]] = field(default_factory=list)


def _looks_like_hindi_line(line: str) -> bool:
    if not line:
        return False
    deva = len(_DEVANAGARI_RE.findall(line))
    alpha = sum(1 for c in line if c.isalpha())
    return alpha > 0 and (deva / alpha) > 0.35


def _looks_like_toc_line(line: str) -> bool:
    return bool(re.search(r"\.{4,}|\.\s\.\s\.", line))


def _extract_cross_refs(text: str, self_ref: str) -> list[tuple[str, str]]:
    seen: set[str] = set()
    refs: list[tuple[str, str]] = []
    for m in _XREF_RE.finditer(text):
        kind = m.group(1).lower()
        num = m.group(2).strip()
        if kind.startswith("section"):
            norm = f"Section {num}"
        elif kind.startswith("rule"):
            norm = f"Rule {num}"
        else:
            continue
        if norm.lower() == self_ref.lower() or norm.lower() in seen:
            continue
        seen.add(norm.lower())
        refs.append((norm, m.group(0).strip()))
    return refs[:40]


def _build_canonical_ref(unit_kind: str, label: str) -> str:
    if unit_kind == "rule":
        return f"Rule {label}"
    if unit_kind == "section":
        return f"Section {label}"
    return label.title()


def _parse_num(label: str) -> int:
    m = re.match(r"^(\d+)", label)
    return int(m.group(1)) if m else 0


def _extract_title(rest: str, next_lines: list[str], is_act: bool) -> str:
    """Extract a clean heading title without cutting intra-word hyphens."""
    candidate = rest.strip()
    # Remove leading "(1) " for heading extraction when present (e.g., IT Rules 3, DPDP Act 8)
    stripped = re.sub(r"^\(\d+\)\s*", "", candidate)
    m_sep = _HEADING_SEP_RE.search(stripped)
    if m_sep and m_sep.start() >= 3:
        title = stripped[: m_sep.start()].strip(" .—–-:")
        if 2 <= len(title) <= 160:
            return title

    # If the heading wraps onto the next line before an em-dash/en-dash (e.g., DPDP Rules Rule 5)
    if next_lines and not re.match(r"^\(\d+\)", candidate):
        combined = f"{stripped} {next_lines[0].strip()}"
        m_sep2 = _HEADING_SEP_RE.search(combined)
        if m_sep2 and 3 <= m_sep2.start() <= 170:
            return combined[: m_sep2.start()].strip(" .—–-:")

    # Fallback: concise opening phrase (e.g., Indian Parliament Gazette Act PDFs like DPDP Act 2023)
    if is_act:
        clean = stripped.rstrip(".,;:—–-")
        if len(clean) > 95:
            cut = clean[:95].rsplit(" ", 1)[0]
            return f"{cut}..."
        return clean

    return stripped[:100].strip(" .—–-:")


def parse_hierarchy(
    extraction: ExtractionResult,
    doc_type: str,
    short_code: str,
    default_title: str,
) -> tuple[list[ParsedSection], list[str]]:
    """Parse extracted pages into hierarchical statutory sections without silently dropping text."""
    warnings = list(extraction.warnings)
    unit_kind = "rule" if doc_type == "rules" else "section"
    is_act = doc_type != "rules"

    tagged_lines: list[tuple[int, str]] = []
    skipped_hindi_lines = 0
    for page in extraction.pages:
        if page.is_empty:
            continue
        for raw_ln in page.text.splitlines():
            ln = raw_ln.strip()
            if not ln:
                continue
            if _looks_like_hindi_line(ln):
                skipped_hindi_lines += 1
                continue
            if _GAZETTE_NOISE_RE.match(ln):
                continue
            tagged_lines.append((page.page_number, ln))

    if skipped_hindi_lines:
        warnings.append(
            f"Skipped {skipped_hindi_lines} predominantly Devanagari (Hindi) line(s) from bilingual Gazette PDF "
            "during English section indexing; original PDF retains full bilingual text."
        )

    if not tagged_lines:
        return [
            ParsedSection(
                node_type="document_body",
                label="FULL",
                canonical_ref="Full Document",
                title=default_title,
                text="",
                page_start=1,
                page_end=max(1, extraction.page_count),
                sort_order=0,
            )
        ], warnings + ["No readable English text could be extracted from this document."]

    # Skip "ARRANGEMENT OF SECTIONS" TOC block if present
    body_start_idx = 0
    seen_arrangement = False
    for idx, (_, ln) in enumerate(tagged_lines[:600]):
        if "ARRANGEMENT OF SECTIONS" in ln.upper() or "ARRANGEMENT OF RULES" in ln.upper():
            seen_arrangement = True
        if seen_arrangement and idx > 10:
            if re.search(r"An Act to|In exercise of the powers conferred|BE it enacted by Parliament", ln, re.I):
                body_start_idx = idx
                break

    if body_start_idx > 0:
        warnings.append(
            f"Detected statutory Arrangement/TOC block (first {body_start_idx} line(s)); indexed enacted body text."
        )

    lines = tagged_lines[body_start_idx:]
    # Merge standalone statutory number lines like "3." or "12A." with the following line
    merged_lines: list[tuple[int, str]] = []
    idx_m = 0
    while idx_m < len(lines):
        pg, ln = lines[idx_m]
        if re.match(r"^\d{1,3}[A-Z]{0,2}\.$", ln) and idx_m + 1 < len(lines):
            _, nxt = lines[idx_m + 1]
            merged_lines.append((pg, f"{ln} {nxt}"))
            idx_m += 2
        else:
            merged_lines.append((pg, ln))
            idx_m += 1
    lines = merged_lines

    nodes: list[ParsedSection] = []
    current_parent_sort: int | None = None
    in_schedule = False
    current_lines: list[str] = []
    current_node: ParsedSection | None = None
    last_unit_num = 0
    seen_unit_labels: set[str] = set()
    preamble_lines: list[tuple[int, str]] = []
    sort_counter = 0

    def flush_preamble() -> None:
        nonlocal preamble_lines, sort_counter
        if preamble_lines and not nodes and current_node is None:
            text = "\n".join(t for _, t in preamble_lines).strip()
            nodes.append(
                ParsedSection(
                    node_type="preamble",
                    label="PREAMBLE",
                    canonical_ref="Preamble",
                    title=f"{default_title} — Preamble",
                    text=text,
                    page_start=preamble_lines[0][0],
                    page_end=preamble_lines[-1][0],
                    sort_order=sort_counter,
                )
            )
            sort_counter += 1
            preamble_lines = []

    def flush_current() -> None:
        nonlocal current_node, current_lines
        if current_node is not None:
            body = "\n".join(current_lines).strip()
            current_node.text = body
            current_node.cross_refs = _extract_cross_refs(body, current_node.canonical_ref)
            nodes.append(current_node)
            current_node = None
            current_lines = []

    for i, (page_num, ln) in enumerate(lines):
        if _looks_like_toc_line(ln):
            continue

        # Part / Chapter / Schedule boundaries
        m_part = _PART_RE.match(ln)
        m_chap = _CHAPTER_RE.match(ln)
        m_sched = _SCHEDULE_RE.match(ln)

        if m_part and len(ln) < 120 and ln.startswith("PART "):
            flush_preamble()
            flush_current()
            label = re.sub(r"\s+", " ", m_part.group(1).strip().upper())
            title = m_part.group(2).strip(" .—–-:")
            current_node = ParsedSection(
                node_type="part",
                label=label,
                canonical_ref=_build_canonical_ref("part", label),
                title=title,
                text="",
                page_start=page_num,
                page_end=page_num,
                sort_order=sort_counter,
                parent_sort_order=None,
            )
            current_parent_sort = sort_counter
            in_schedule = False
            sort_counter += 1
            current_lines = [ln]
            continue

        if m_chap and len(ln) < 140 and ln.startswith("CHAPTER "):
            flush_preamble()
            flush_current()
            label = re.sub(r"\s+", " ", m_chap.group(1).strip().upper())
            title = m_chap.group(2).strip(" .—–-:")
            current_node = ParsedSection(
                node_type="chapter",
                label=label,
                canonical_ref=_build_canonical_ref("chapter", label),
                title=title,
                text="",
                page_start=page_num,
                page_end=page_num,
                sort_order=sort_counter,
                parent_sort_order=None,
            )
            current_parent_sort = sort_counter
            in_schedule = False
            sort_counter += 1
            current_lines = [ln]
            continue

        if m_sched and len(ln) < 140 and ln.upper().startswith(
            ("FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH", "THE FIRST", "THE SECOND", "THE THIRD", "THE FOURTH", "SCHEDULE")
        ):
            # Guard against prose sentences referencing a schedule ("Second Schedule shall...")
            if not re.search(r"\b(shall|may|means|provides|specifies|referred|under)\b", ln, re.I):
                flush_preamble()
                flush_current()
                label = re.sub(r"\s+", " ", m_sched.group(1).strip().upper())
                title = m_sched.group(2).strip(" .—–-:")
                current_node = ParsedSection(
                    node_type="schedule",
                    label=label,
                    canonical_ref=_build_canonical_ref("schedule", label),
                    title=title,
                    text="",
                    page_start=page_num,
                    page_end=page_num,
                    sort_order=sort_counter,
                    parent_sort_order=None,
                )
                current_parent_sort = sort_counter
                in_schedule = True
                sort_counter += 1
                current_lines = [ln]
                continue

        # Section / Rule heading detection (skip numbered sub-items inside Schedules)
        m_unit = _UNIT_START_RE.match(ln) if not in_schedule else None
        if m_unit:
            label = m_unit.group(1).strip().upper()
            rest = m_unit.group(2).strip()
            num_val = _parse_num(label)
            max_num = 80 if doc_type == "rules" else 200
            has_letter_suffix = bool(re.match(r"^\d+[A-Z]+$", label))

            # Sequential monotonicity prevents matching random numbered lists or years
            is_valid_start = (
                1 <= num_val <= max_num
                and label not in seen_unit_labels
                and (
                    (last_unit_num == 0 and num_val == 1)
                    or (last_unit_num > 0 and num_val == last_unit_num + 1)
                    or (last_unit_num > 0 and num_val == last_unit_num and has_letter_suffix)
                    or (last_unit_num > 0 and has_letter_suffix and last_unit_num <= num_val <= last_unit_num + 2)
                    or (last_unit_num > 0 and last_unit_num < num_val <= last_unit_num + 5 and bool(_HEADING_SEP_RE.search(rest[:150])))
                )
            )
            # For section/rule #1+, avoid matching stray footnotes like "1. Inserted by..."
            if is_valid_start and not re.match(r"^(?:Ins\.|Subs\.|Omitted|Rep\.|w\.e\.f\.|See\s)", rest, re.I):
                # Require uppercase letter or "(1)" right after "N."
                if re.match(r"^(?:\(\d+\)\s*|[A-Z])", rest):
                    flush_preamble()
                    flush_current()
                    lookahead = [t for _, t in lines[i + 1 : i + 3]]
                    title = _extract_title(rest, lookahead, is_act=is_act)
                    canonical = _build_canonical_ref(unit_kind, label)
                    current_node = ParsedSection(
                        node_type=unit_kind,
                        label=label,
                        canonical_ref=canonical,
                        title=title,
                        text="",
                        page_start=page_num,
                        page_end=page_num,
                        sort_order=sort_counter,
                        parent_sort_order=current_parent_sort,
                    )
                    sort_counter += 1
                    seen_unit_labels.add(label)
                    if num_val > last_unit_num:
                        last_unit_num = num_val
                    current_lines = [ln]
                    continue

        if current_node is not None:
            current_node.page_end = page_num
            current_lines.append(ln)
        else:
            preamble_lines.append((page_num, ln))

    flush_current()

    unit_nodes = [n for n in nodes if n.node_type in {"section", "rule"}]
    if not unit_nodes:
        full_text = "\n".join(ln for _, ln in lines).strip()
        warnings.append(
            f"No numbered {unit_kind} headings matched automatically for {short_code}; stored full extracted text as a single searchable node."
        )
        return [
            ParsedSection(
                node_type="document_body",
                label="FULL",
                canonical_ref="Full Document",
                title=default_title,
                text=full_text,
                page_start=lines[0][0],
                page_end=lines[-1][0],
                sort_order=0,
                cross_refs=_extract_cross_refs(full_text, "Full Document"),
            )
        ], warnings

    return nodes, warnings
