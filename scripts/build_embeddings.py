"""Build persistent local ONNX BAAI/bge-small-en-v1.5 vector index for all current corpus chunks."""

from __future__ import annotations

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

# pyrefly: ignore[missing-import]
from app.core.config import get_settings
# pyrefly: ignore[missing-import]
from app.db.database import get_connection
# pyrefly: ignore[missing-import]
from app.retrieval.embeddings import EmbeddingService
# pyrefly: ignore[missing-import]
from app.retrieval.vector_store import VectorStore


def main() -> None:
    settings = get_settings()
    t0 = time.perf_counter()
    cache_dir = settings.resolve_path(settings.embedding_cache_dir)
    embedder = EmbeddingService(model_name=settings.embedding_model, cache_dir=cache_dir)
    store = VectorStore(settings.vector_path)

    with get_connection(settings.db_path) as conn:
        count = store.rebuild(conn, embedder)
    elapsed = time.perf_counter() - t0
    print(f"[EMBEDDINGS] Built local ONNX index ({settings.embedding_model}): {count} chunks in {elapsed:.1f}s")
    print(f"  Matrix: {store.matrix_path} ({store.matrix_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
