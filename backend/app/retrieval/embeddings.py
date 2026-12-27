"""Local CPU embeddings via fastembed (ONNX Runtime) with BAAI/bge-small-en-v1.5.

Zero PyTorch required (~67 MB quantized ONNX model, <150 MB RAM).
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger("lextrace.embeddings")


class EmbeddingService:
    """Thread-safe lazy loader for local ONNX text embeddings."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5", cache_dir: Path | None = None) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self._model: Any = None
        self._lock = threading.Lock()
        self._load_error: str | None = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    def _ensure_model(self) -> Any:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                from fastembed import TextEmbedding  # type: ignore[import-not-found]

                kwargs: dict[str, Any] = {"model_name": self.model_name}
                if self.cache_dir is not None:
                    self.cache_dir.mkdir(parents=True, exist_ok=True)
                    kwargs["cache_dir"] = str(self.cache_dir)
                logger.info("Loading local ONNX embedding model", extra={"extra_fields": {"model": self.model_name}})
                self._model = TextEmbedding(**kwargs)
                self._load_error = None
            except Exception as exc:
                self._load_error = str(exc)
                logger.warning("Failed to load embedding model", extra={"extra_fields": {"error": str(exc)}})
                raise
        return self._model

    def embed_texts(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        """Return L2-normalized float32 matrix of shape (len(texts), dim)."""
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        model = self._ensure_model()
        vecs = list(model.embed(texts, batch_size=batch_size))
        arr = np.asarray(vecs, dtype=np.float32)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return arr / norms

    def embed_query(self, query: str) -> np.ndarray:
        """Embed a single search query (adds BGE query instruction if applicable)."""
        prefix = "Represent this sentence for searching relevant passages: " if "bge" in self.model_name.lower() else ""
        return self.embed_texts([prefix + query])[0]
