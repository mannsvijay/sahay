"""Chunk scheme data and index it in ChromaDB (PRD 8.6).

The API builds an in-memory index at startup, so this script is only needed to
inspect the index or to build a persistent copy:
    python scripts/ingest_rag.py                     # build in memory and run a test query
    python scripts/ingest_rag.py --persist .chroma   # write a persistent ChromaDB folder
    python scripts/ingest_rag.py --query "widow pension documents"
"""
from __future__ import annotations

import argparse

from _common import BACKEND  # noqa: F401
from app.rag.retriever import Retriever
from app.services.data_store import DataStore


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--persist", default=None, help="folder for a persistent ChromaDB copy")
    ap.add_argument("--query", default="old age pension documents")
    args = ap.parse_args()
    store = DataStore()
    r = Retriever(persist_path=args.persist)
    n = r.build(store.all(), store.documents)
    print(f"Indexed {n} chunks from {len(store.schemes)} schemes using backend '{r.backend}'.")
    for hit in r.query(args.query, k=5):
        print(f"{hit['score']:.3f}  {hit['id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
