"""PDF text extraction using PyMuPDF (fitz) with page numbers & warning reporting."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pymupdf


@dataclass
class ExtractedPage:
    page_number: int  # 1-indexed
    text: str
    is_mostly_non_ascii: bool = False
    is_empty: bool = False


@dataclass
class ExtractionResult:
    pages: list[ExtractedPage]
    page_count: int
    warnings: list[str] = field(default_factory=list)


def _non_ascii_ratio(text: str) -> float:
    chars = [c for c in text if not c.isspace()]
    if not chars:
        return 0.0
    non_ascii = sum(1 for c in chars if ord(c) > 127)
    return non_ascii / len(chars)


def _clean_page_text(raw: str) -> str:
    # Normalize line endings and remove stray form-feeds / null bytes
    text = raw.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    lines = [ln.rstrip() for ln in text.split("\n")]
    return "\n".join(lines).strip()


def extract_pdf(file_path: Path) -> ExtractionResult:
    """Extract text page-by-page from a PDF, never silently discarding empty/scanned pages."""
    warnings: list[str] = []
    pages: list[ExtractedPage] = []

    try:
        doc = pymupdf.open(str(file_path))
    except Exception as exc:
        return ExtractionResult(pages=[], page_count=0, warnings=[f"PDF open error: {exc}"])

    with doc:
        page_count = doc.page_count
        empty_pages: list[int] = []
        non_ascii_pages: list[int] = []

        for idx in range(page_count):
            page_num = idx + 1
            try:
                page = doc.load_page(idx)
                text = _clean_page_text(page.get_text("text"))
            except Exception as exc:
                warnings.append(f"Page {page_num}: extraction error ({exc}).")
                pages.append(ExtractedPage(page_number=page_num, text="", is_empty=True))
                empty_pages.append(page_num)
                continue

            if len(text) < 25:
                empty_pages.append(page_num)
                pages.append(ExtractedPage(page_number=page_num, text=text, is_empty=True))
                continue

            ratio = _non_ascii_ratio(text)
            is_non_ascii = ratio > 0.35
            if is_non_ascii:
                non_ascii_pages.append(page_num)

            pages.append(
                ExtractedPage(
                    page_number=page_num,
                    text=text,
                    is_mostly_non_ascii=is_non_ascii,
                    is_empty=False,
                )
            )

        if empty_pages:
            sample = ", ".join(str(p) for p in empty_pages[:15])
            suffix = "..." if len(empty_pages) > 15 else ""
            warnings.append(
                f"{len(empty_pages)} page(s) yielded little/no selectable text (possible scanned image or graphic): {sample}{suffix}."
            )
        if non_ascii_pages:
            warnings.append(
                f"{len(non_ascii_pages)} page(s) contain >35% non-ASCII characters (likely bilingual Hindi/Devanagari Gazette layout); "
                "non-English blocks are preserved and flagged for review."
            )

    return ExtractionResult(pages=pages, page_count=page_count, warnings=warnings)
