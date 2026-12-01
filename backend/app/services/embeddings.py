"""Sentence-Transformers embeddings with a TF-IDF fallback.

The fallback keeps the app usable on machines where torch / sentence-transformers
are not installed yet (results are less semantic but still useful).
"""
from __future__ import annotations

import logging
import threading

import numpy as np

from ..config import settings

log = logging.getLogger(__name__)
_model = None
_lock = threading.Lock()
_backend = "unloaded"


def _load():
    global _model, _backend
    with _lock:
        if _model is not None or _backend == "tfidf":
            return
        try:
            from sentence_transformers import SentenceTransformer

            _model = SentenceTransformer(settings.EMBEDDING_MODEL)
            _backend = "sentence-transformers"
            log.info("Loaded embedding model %s", settings.EMBEDDING_MODEL)
        except Exception as e:  # pragma: no cover
            log.warning("sentence-transformers unavailable (%s); using TF-IDF fallback", e)
            _backend = "tfidf"


def backend_name() -> str:
    _load()
    return _backend


def embed(texts: list[str]) -> np.ndarray:
    """Return L2-normalised embeddings (rows) for the given texts."""
    if not texts:
        return np.zeros((0, 384), dtype="float32")
    _load()
    if _model is not None:
        vecs = _model.encode(texts, batch_size=64, show_progress_bar=False, normalize_embeddings=True)
        return np.asarray(vecs, dtype="float32")
    return _tfidf_embed(texts)


def _tfidf_embed(texts: list[str]) -> np.ndarray:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize

    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1, sublinear_tf=True)
    m = vec.fit_transform(texts)
    return normalize(m).toarray().astype("float32")


def embed_query_against(corpus_texts: list[str], query: str) -> tuple[np.ndarray, np.ndarray]:
    """Embed corpus+query in one space (needed for the TF-IDF fallback)."""
    _load()
    if _model is not None:
        return embed(corpus_texts), embed([query])[0]
    allv = _tfidf_embed(corpus_texts + [query])
    return allv[:-1], allv[-1]
