"""Optional meaning search with a small open embedding model, run locally.

Only used when "Meaning search" is switched on in the sidebar. The model (BAAI/bge-small-en-v1.5, about 130 MB)
is downloaded once from Hugging Face; after that nothing leaves the computer. Texts are short labels (interest
names, advertiser names, account names), never captions or messages.
"""
from __future__ import annotations

import numpy as np
import streamlit as st

MODEL = "BAAI/bge-small-en-v1.5"


def available() -> bool:
    try:
        import sentence_transformers  # noqa: F401
        return True
    except ImportError:
        return False


@st.cache_resource(show_spinner="Loading the meaning-search model (first time: downloading ~130 MB)…")
def _model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL)


@st.cache_data(show_spinner="Comparing meanings…", max_entries=16)
def encode(texts: tuple[str, ...]) -> np.ndarray:
    """Unit-length vectors, so a dot product is a cosine similarity."""
    return _model().encode(list(texts), normalize_embeddings=True, batch_size=256, show_progress_bar=False)


def nearest(query_terms: list[str], candidates: list[str], k: int = 25) -> list[tuple[str, float]]:
    """Candidates closest in meaning to the average of the query terms."""
    if not candidates or not query_terms:
        return []
    q = encode(tuple(query_terms)).mean(0)
    q /= np.linalg.norm(q)
    sims = encode(tuple(candidates)) @ q
    order = np.argsort(-sims)[:k]
    return [(candidates[i], float(sims[i])) for i in order]
