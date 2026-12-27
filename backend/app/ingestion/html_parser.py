"""Safe HTML extraction using BeautifulSoup; strips scripts/styles and treats content as untrusted data."""

from __future__ import annotations

from pathlib import Path

from bs4 import BeautifulSoup

from app.ingestion.pdf_parser import ExtractedPage, ExtractionResult

_DROP_TAGS = {"script", "style", "noscript", "iframe", "object", "embed", "svg", "form", "nav", "footer"}


def extract_html(file_path: Path) -> ExtractionResult:
    warnings: list[str] = []
    raw_bytes = file_path.read_bytes()
    try:
        html = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        html = raw_bytes.decode("latin-1", errors="replace")
        warnings.append("HTML decoded using latin-1 fallback (invalid UTF-8 bytes detected).")

    soup = BeautifulSoup(html, "lxml")

    removed_count = 0
    for tag in soup.find_all(_DROP_TAGS):
        tag.decompose()
        removed_count += 1
    if removed_count:
        warnings.append(f"Sanitized {removed_count} non-content/active HTML element(s) (scripts, styles, embeds, nav).")

    # Preserve block boundaries with newlines so section heading regexes work cleanly
    for block in soup.find_all(["h1", "h2", "h3", "h4", "p", "div", "li", "tr", "br", "section", "article"]):
        if block.name == "br":
            block.replace_with("\n")
        else:
            block.insert_before("\n")
            block.insert_after("\n")

    text = soup.get_text(" ", strip=False)
    lines = [" ".join(ln.split()) for ln in text.splitlines()]
    cleaned = "\n".join(ln for ln in lines if ln).strip()

    if len(cleaned) < 25:
        warnings.append("HTML yielded very little readable text after sanitization.")

    return ExtractionResult(
        pages=[ExtractedPage(page_number=1, text=cleaned, is_empty=len(cleaned) < 25)],
        page_count=1,
        warnings=warnings,
    )
