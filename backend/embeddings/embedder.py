"""Local multilingual embeddings (no API key, no cost, text stays on this machine).

multilingual-e5 models REQUIRE prefixes: "passage: " for documents and
"query: " for user questions. Without them retrieval quality drops.
"""

from __future__ import annotations

from functools import lru_cache

MODEL_NAME = "intfloat/multilingual-e5-small"


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer  # lazy: heavy import

    return SentenceTransformer(MODEL_NAME)


def embed_passages(texts: list[str]) -> list[list[float]]:
    vectors = _model().encode(
        [f"passage: {t}" for t in texts], normalize_embeddings=True, show_progress_bar=False
    )
    return vectors.tolist()


def embed_query(text: str) -> list[float]:
    vector = _model().encode(f"query: {text}", normalize_embeddings=True)
    return vector.tolist()
