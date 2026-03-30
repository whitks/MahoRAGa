import numpy as np
from sentence_transformers import SentenceTransformer
from typing import Optional
import os

MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIM = 384

_model: Optional[SentenceTransformer] = None


def _embeddings_disabled() -> bool:
    return os.getenv("MAHORAGA_DISABLE_EMBEDDINGS", "0").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def _ensure_enabled() -> None:
    if _embeddings_disabled():
        raise RuntimeError(
            "Embedding subsystem is disabled (MAHORAGA_DISABLE_EMBEDDINGS=1). "
            "Use session-tree tools for tree-only testing."
        )


def get_model() -> SentenceTransformer:
    _ensure_enabled()
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def embed(text: str) -> list[float]:
    _ensure_enabled()
    model = get_model()
    embedding = model.encode(text, convert_to_numpy=True)
    return embedding.tolist()


def embed_batch(texts: list[str]) -> list[list[float]]:
    _ensure_enabled()
    model = get_model()
    embeddings = model.encode(texts, convert_to_numpy=True)
    return embeddings.tolist()


def cosine_similarity(vec1: list[float], vec2: list[float]) -> float:
    v1 = np.array(vec1)
    v2 = np.array(vec2)
    dot_product = np.dot(v1, v2)
    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return float(dot_product / (norm1 * norm2))


def warmup() -> None:
    _ensure_enabled()
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    _model.encode("warmup", convert_to_numpy=True)
