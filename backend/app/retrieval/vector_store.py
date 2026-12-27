"""Persistent local NumPy cosine-similarity vector store mapped to SQLite chunks."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

import numpy as np

from app.retrieval.embeddings import EmbeddingService


class VectorStore:
    """Stores L2-normalized float32 chunk embeddings in vectors.npy + chunk_ids.json.

    For statutory corpora (~300–5,000 chunks), exact matrix multiplication takes <2 ms on CPU,
    uses <8 MB RAM, and avoids heavyweight vector database servers.
    """

    def __init__(self, index_dir: Path) -> None:
        self.index_dir = index_dir
        self.matrix_path = index_dir / "vectors.npy"
        self.meta_path = index_dir / "chunk_ids.json"
        self._lock = threading.Lock()
        self._matrix: np.ndarray | None = None
        self._chunk_ids: list[str] = []

    def is_ready(self) -> bool:
        return self.matrix_path.exists() and self.meta_path.exists()

    def count(self) -> int:
        if self._matrix is not None:
            return int(self._matrix.shape[0])
        if self.meta_path.exists():
            try:
                return len(json.loads(self.meta_path.read_text(encoding="utf-8")))
            except Exception:
                return 0
        return 0

    def _load(self) -> tuple[np.ndarray, list[str]]:
        if self._matrix is not None and self._chunk_ids:
            return self._matrix, self._chunk_ids
        if not self.is_ready():
            return np.zeros((0, 384), dtype=np.float32), []
        self._matrix = np.load(str(self.matrix_path))
        self._chunk_ids = json.loads(self.meta_path.read_text(encoding="utf-8"))
        return self._matrix, self._chunk_ids

    def rebuild(self, conn: sqlite3.Connection, embedder: EmbeddingService) -> int:
        """Embed all chunks belonging to current document versions and persist index atomically."""
        rows = conn.execute(
            """
            SELECT c.id, c.text
            FROM chunks c
            JOIN document_versions v ON v.id = c.doc_version_id AND v.is_current = 1
            ORDER BY c.doc_version_id, c.section_id, c.chunk_index
            """
        ).fetchall()
        if not rows:
            return 0
        chunk_ids = [r["id"] for r in rows]
        texts = [r["text"] for r in rows]
        matrix = embedder.embed_texts(texts, batch_size=32)

        with self._lock:
            self.index_dir.mkdir(parents=True, exist_ok=True)
            tmp_mat = self.index_dir / "vectors.tmp.npy"
            tmp_meta = self.index_dir / "chunk_ids.tmp.json"
            np.save(str(tmp_mat), matrix)
            tmp_meta.write_text(json.dumps(chunk_ids), encoding="utf-8")
            tmp_mat.replace(self.matrix_path)
            tmp_meta.replace(self.meta_path)
            self._matrix = matrix
            self._chunk_ids = chunk_ids

            # Persist row mappings in SQLite
            conn.execute("UPDATE chunks SET embedding_row = NULL")
            conn.executemany(
                "UPDATE chunks SET embedding_row = ? WHERE id = ?",
                [(idx, cid) for idx, cid in enumerate(chunk_ids)],
            )
        return len(chunk_ids)

    def append_for_version(
        self, conn: sqlite3.Connection, doc_version_id: str, embedder: EmbeddingService
    ) -> int:
        """Incrementally embed chunks for a newly uploaded document version."""
        if not self.is_ready():
            return self.rebuild(conn, embedder)
        rows = conn.execute(
            "SELECT id, text FROM chunks WHERE doc_version_id = ? ORDER BY section_id, chunk_index",
            (doc_version_id,),
        ).fetchall()
        if not rows:
            return 0
        new_ids = [r["id"] for r in rows]
        new_vecs = embedder.embed_texts([r["text"] for r in rows], batch_size=32)

        with self._lock:
            matrix, chunk_ids = self._load()
            start_row = len(chunk_ids)
            combined = np.vstack([matrix, new_vecs]) if matrix.size else new_vecs
            chunk_ids = list(chunk_ids) + new_ids
            np.save(str(self.matrix_path), combined)
            self.meta_path.write_text(json.dumps(chunk_ids), encoding="utf-8")
            self._matrix = combined
            self._chunk_ids = chunk_ids
            conn.executemany(
                "UPDATE chunks SET embedding_row = ? WHERE id = ?",
                [(start_row + i, cid) for i, cid in enumerate(new_ids)],
            )
        return len(new_ids)

    def search(self, query_vec: np.ndarray, top_k: int = 15) -> list[tuple[str, float]]:
        """Return list of (chunk_id, cosine_similarity) sorted descending."""
        with self._lock:
            matrix, chunk_ids = self._load()
        if matrix.size == 0 or not chunk_ids:
            return []
        scores = matrix @ query_vec.astype(np.float32)
        k = min(top_k, len(chunk_ids))
        top_idx = np.argpartition(scores, -k)[-k:]
        top_idx = top_idx[np.argsort(scores[top_idx])[::-1]]
        return [(chunk_ids[int(i)], float(scores[int(i)])) for i in top_idx]
