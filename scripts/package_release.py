"""Create a clean, secret-free versioned release ZIP under releases/lextrace-ai-v1.0.0.zip."""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "releases"
OUT_ZIP = OUT_DIR / "lextrace-ai-v1.0.0.zip"

EXCLUDE_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "dist",
    "__pycache__",
    ".pytest_cache",
    "releases",
    ".vite",
    "storage",
}
EXCLUDE_FILES = {".env", ".env.local"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".zip", ".db", ".db-wal", ".db-shm"}


def should_include(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    for part in rel.parts:
        if part in EXCLUDE_DIRS:
            return False
    if path.name in EXCLUDE_FILES or path.suffix.lower() in EXCLUDE_SUFFIXES:
        return False
    return True


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(ROOT.rglob("*")):
            if p.is_file() and should_include(p):
                arcname = f"lextrace-ai-v1.0.0/{p.relative_to(ROOT).as_posix()}"
                zf.write(p, arcname=arcname)
                count += 1
    size_mb = OUT_ZIP.stat().st_size / (1024 * 1024)
    print(f"[RELEASE] Packaged {count} files -> {OUT_ZIP} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
