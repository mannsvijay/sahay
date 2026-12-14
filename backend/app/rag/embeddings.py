"""Embedding functions for ChromaDB.

* HashingEmbedder (default, EMBEDDING_BACKEND=hash): deterministic hashed
  character n-grams + word unigrams. Works offline for Hindi, English and
  Hinglish, needs no model download and ~0 MB RAM — right for free hosting
  and for tests.
* SentenceTransformerEmbedder (EMBEDDING_BACKEND=sentence_transformers):
  intfloat/multilingual-e5-small (PRD 12). Needs `pip install sentence-transformers`
  and ~500 MB RAM; recommended on a Hugging Face Space.
"""
from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import Any, Sequence

log = logging.getLogger(__name__)

DIM = 768


def _tokens(text: str) -> list[str]:
    text = text.lower()
    words = re.findall(r"[a-z0-9]+|[ऀ-ॿ]+", text)
    feats = [f"w:{w}" for w in words]
    for w in words:
        padded = f"#{w}#"
        for n in (3, 4):
            feats.extend(f"c{n}:{padded[i:i + n]}" for i in range(max(0, len(padded) - n + 1)))
    return feats


class HashingEmbedder:
    """Signed feature hashing into a fixed-size, L2-normalised vector."""

    def __init__(self, dim: int = DIM) -> None:
        self.dim = dim

    @staticmethod
    def name() -> str:  # chromadb >= 0.5 expects a name
        return "sahay-hashing"

    def is_legacy(self) -> bool:  # chromadb compatibility shim
        return False

    def get_config(self) -> dict[str, Any]:
        return {"dim": self.dim}

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for f in _tokens(text):
            h = int.from_bytes(hashlib.blake2b(f.encode("utf-8"), digest_size=8).digest(), "little")
            idx = h % self.dim
            sign = 1.0 if (h >> 63) & 1 else -1.0
            weight = 2.0 if f.startswith("w:") else 1.0
            vec[idx] += sign * weight
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def __call__(self, input: Sequence[str]) -> list[list[float]]:  # noqa: A002 - chromadb signature
        return [self.embed(t) for t in input]

    def embed_documents(self, input: Sequence[str]) -> list[list[float]]:  # noqa: A002
        return self(input)

    def embed_query(self, input: Sequence[str]) -> list[list[float]]:  # noqa: A002
        return self(input)


class SentenceTransformerEmbedder:
    """multilingual-e5 style model with the 'query: ' / 'passage: ' prefixes it was trained with."""

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer  # optional dependency
        self.model = SentenceTransformer(model_name)
        self.e5 = "e5" in model_name.lower()

    @staticmethod
    def name() -> str:
        return "sahay-sentence-transformers"

    def is_legacy(self) -> bool:
        return False

    def get_config(self) -> dict[str, Any]:
        return {}

    def _encode(self, texts: Sequence[str], prefix: str) -> list[list[float]]:
        if self.e5:
            texts = [prefix + t for t in texts]
        return self.model.encode(list(texts), normalize_embeddings=True).tolist()

    def __call__(self, input: Sequence[str]) -> list[list[float]]:  # noqa: A002
        return self._encode(input, "passage: ")

    def embed_documents(self, input: Sequence[str]) -> list[list[float]]:  # noqa: A002
        return self._encode(input, "passage: ")

    def embed_query(self, input: Sequence[str]) -> list[list[float]]:  # noqa: A002
        return self._encode(input, "query: ")


def make_embedder(backend: str, model_name: str) -> Any:
    if backend == "sentence_transformers":
        try:
            return SentenceTransformerEmbedder(model_name)
        except Exception as exc:  # noqa: BLE001 - optional dependency / download failure
            log.warning("Could not load %s (%s); falling back to hashing embeddings", model_name, exc)
    return HashingEmbedder()
