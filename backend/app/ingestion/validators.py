"""Upload file validation, MIME verification, size limits, and safe filename handling."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from app.core.errors import ValidationError

ALLOWED_EXTENSIONS = {".pdf", ".html", ".htm"}
PDF_MAGIC = b"%PDF-"
_HTML_SNIFF_RE = re.compile(rb"^\s*(?:<!doctype\s+html|<html|<head|<body|<div|<section|<article|<p|<h[1-6])", re.I)


def sanitize_filename(name: str) -> str:
    """Strip directory components and unsafe characters to prevent path traversal."""
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    if not cleaned:
        cleaned = "document"
    return cleaned[:120]


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_upload(filename: str, data: bytes, max_mb: int = 25) -> tuple[str, str]:
    """Return (safe_filename, detected_mime) or raise ValidationError."""
    if not data:
        raise ValidationError("Uploaded file is empty.")

    max_bytes = max_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise ValidationError(f"File exceeds maximum allowed size of {max_mb} MB.")

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError("Only PDF (.pdf) and HTML (.html, .htm) files are allowed.")

    head = data[:1024]
    if ext == ".pdf":
        if not head.lstrip().startswith(PDF_MAGIC):
            raise ValidationError("File content does not match a valid PDF signature (%PDF-).")
        return safe_name, "application/pdf"

    # HTML / HTM check (reject binary payloads disguised as HTML)
    if b"\x00" in head:
        raise ValidationError("HTML file appears to contain binary data.")
    if not _HTML_SNIFF_RE.search(head) and b"<" not in head:
        raise ValidationError("File content does not appear to be valid HTML.")
    return safe_name, "text/html"
