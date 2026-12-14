"""Vector search over scheme chunks with ChromaDB (embedded, in-memory by default).

Embeddings are computed by Sahay's own embedder and passed to Chroma directly,
so Chroma never downloads a model. If chromadb is not importable, an
equivalent pure-Python cosine search is used instead.
"""
from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from app.config import get_settings
from app.rag.embeddings import make_embedder
from app.rag.ingest import all_chunks

log = logging.getLogger(__name__)


class Retriever:
    def __init__(self, persist_path: Optional[str] = None) -> None:
        s = get_settings()
        self.embedder = make_embedder(s.embedding_backend, s.embedding_model)
        self.persist_path = persist_path
        self.backend = "none"
        self._collection = None
        self._chunks: list[dict[str, Any]] = []
        self._vectors: list[list[float]] = []

    def _embed_docs(self, texts: list[str]) -> list[list[float]]:
        fn = getattr(self.embedder, "embed_documents", self.embedder)
        return fn(texts)

    def _embed_query(self, text: str) -> list[float]:
        fn = getattr(self.embedder, "embed_query", self.embedder)
        return fn([text])[0]

    def build(self, schemes: list[dict[str, Any]], documents: dict[str, dict[str, str]]) -> int:
        """(Re)index all schemes. Returns the number of chunks."""
        chunks = all_chunks(schemes, documents)
        vectors = self._embed_docs([c["text"] for c in chunks])
        self._chunks, self._vectors = chunks, vectors
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            cs = ChromaSettings(anonymized_telemetry=False, allow_reset=True)
            client = chromadb.PersistentClient(path=self.persist_path, settings=cs) if self.persist_path else chromadb.EphemeralClient(settings=cs)
            name = f"schemes_{uuid.uuid4().hex[:8]}"
            if self.persist_path:
                name = "schemes"
                try:
                    client.delete_collection(name)
                except Exception:  # noqa: BLE001 - collection may not exist
                    pass
            col = client.create_collection(name=name, metadata={"hnsw:space": "cosine"}, embedding_function=None)
            batch = 500
            for i in range(0, len(chunks), batch):
                part = chunks[i:i + batch]
                col.add(ids=[c["id"] for c in part], documents=[c["text"] for c in part],
                        metadatas=[c["metadata"] for c in part], embeddings=vectors[i:i + batch])
            self._collection = col
            self.backend = "chromadb"
        except Exception as exc:  # noqa: BLE001 - chromadb missing or failing: use pure python
            log.warning("ChromaDB unavailable (%s); using in-process cosine search", exc)
            self._collection = None
            self.backend = "python"
        return len(chunks)

    def query(self, question: str, k: int = 6, scheme_ids: Optional[list[str]] = None,
              lang: Optional[str] = None) -> list[dict[str, Any]]:
        """Top-k chunks for a question, optionally restricted to some schemes / a language."""
        qv = self._embed_query(question)
        where: dict[str, Any] = {}
        conds = []
        if scheme_ids:
            conds.append({"scheme_id": {"$in": list(scheme_ids)}})
        if lang in ("en", "hi"):
            conds.append({"lang": lang})
        if len(conds) == 1:
            where = conds[0]
        elif conds:
            where = {"$and": conds}
        if self._collection is not None:
            res = self._collection.query(query_embeddings=[qv], n_results=k, where=where or None,
                                         include=["documents", "metadatas", "distances"])
            out = []
            for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]):
                out.append({"id": cid, "text": doc, "metadata": meta, "score": 1.0 - float(dist)})
            return out
        # pure python fallback
        scored = []
        for c, v in zip(self._chunks, self._vectors):
            m = c["metadata"]
            if scheme_ids and m["scheme_id"] not in scheme_ids:
                continue
            if lang in ("en", "hi") and m["lang"] != lang:
                continue
            scored.append((sum(a * b for a, b in zip(qv, v)), c))
        scored.sort(key=lambda x: -x[0])
        return [{"id": c["id"], "text": c["text"], "metadata": c["metadata"], "score": s} for s, c in scored[:k]]


_retriever: Optional[Retriever] = None


def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        from app.services.data_store import get_store
        store = get_store()
        _retriever = Retriever()
        _retriever.build(store.all(), store.documents)
    return _retriever


def reset_retriever() -> None:
    global _retriever
    _retriever = None
