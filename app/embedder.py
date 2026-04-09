"""
embedder.py — Singleton wrapper around sentence-transformers.

Model: sentence-transformers/all-MiniLM-L6-v2
  • 384-dimensional embeddings
  • Trained for semantic similarity
  • ~80MB, runs on CPU in <100ms per batch
"""
from __future__ import annotations

import logging
import os
import time

from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_DIM = 384
_model: SentenceTransformer | None = None
_last_load_error: str | None = None
_next_retry_at: float = 0.0

# Default behavior in runtime: do not block requests trying remote downloads.
_ALLOW_REMOTE_DOWNLOAD = os.getenv("EMBEDDER_ALLOW_REMOTE_DOWNLOAD", "0") == "1"
_RETRY_COOLDOWN_SECONDS = int(os.getenv("EMBEDDER_RETRY_COOLDOWN_SECONDS", "120"))


def _get_model() -> SentenceTransformer:
    global _model, _last_load_error, _next_retry_at
    if _model is None:
        now = time.monotonic()
        if now < _next_retry_at:
            remaining = int(_next_retry_at - now)
            raise RuntimeError(
                f"Embedding model unavailable (retry in ~{remaining}s). Last error: {_last_load_error}"
            )

        logger.info("Loading embedding model: %s", _MODEL_NAME)

        try:
            # Fast path: load from local HF cache only.
            _model = SentenceTransformer(_MODEL_NAME, local_files_only=True)
        except Exception as local_err:
            if not _ALLOW_REMOTE_DOWNLOAD:
                _last_load_error = str(local_err)
                _next_retry_at = now + _RETRY_COOLDOWN_SECONDS
                raise RuntimeError(
                    "Embedding model not available in local cache and remote download is disabled. "
                    "Set EMBEDDER_ALLOW_REMOTE_DOWNLOAD=1 to allow online download."
                ) from local_err

            logger.warning("Local cache miss; trying remote download for embeddings model")
            try:
                _model = SentenceTransformer(_MODEL_NAME)
            except Exception as remote_err:
                _last_load_error = str(remote_err)
                _next_retry_at = now + _RETRY_COOLDOWN_SECONDS
                raise

        logger.info("Embedding model loaded OK")
        _last_load_error = None
        _next_retry_at = 0.0

    return _model


def encode(texts: list[str]) -> list[list[float]]:
    """Encode a list of texts into embeddings.

    Args:
        texts: List of strings to embed.

    Returns:
        List of float vectors (one per input text).
    """
    if not texts:
        return []
    model = _get_model()
    vectors = model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
    return vectors.tolist()


def warmup() -> None:
    """Pre-load the model on startup so the first request is fast."""
    _get_model()
