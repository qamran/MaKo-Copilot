"""The persistent Chroma collection holding the knowledge base: one collection per embedding model."""

import re
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings

from src.config import Settings, get_settings

COLLECTION = "mako_kb"
E5_MODEL = "intfloat/multilingual-e5-base"


def collection_name(model: str) -> str:
    """Vector sizes differ between models (e5 768, Qwen3 8B 4,096), so each model gets its own collection; e5 keeps
    the original name, so the existing index stays usable as a fallback."""
    return COLLECTION if model == E5_MODEL else f"{COLLECTION}__" + re.sub(r"[^A-Za-z0-9._-]", "-", model)


def open_store(
    settings: Settings | None = None,
    embeddings: Embeddings | None = None,
    persist_dir: Path | None = None,
) -> Chroma:
    name = COLLECTION  # callers passing their own embeddings (tests) keep the base collection
    if embeddings is None or persist_dir is None:
        s = settings or get_settings()
        if embeddings is None:
            from src.rag.embeddings import make_embeddings

            embeddings = make_embeddings(s)
            name = collection_name(s.embedding_model)
        persist_dir = persist_dir or s.vectorstore_dir / "chroma"
    return Chroma(
        collection_name=name,
        embedding_function=embeddings,
        persist_directory=str(persist_dir),
        collection_metadata={"hnsw:space": "cosine"},
    )


def is_empty(kb: Chroma) -> bool:
    return not kb.get(limit=1)["ids"]


def delete_file_chunks(kb: Chroma, file: str) -> int:
    ids = kb.get(where={"file": file})["ids"]
    if ids:
        kb.delete(ids=ids)
    return len(ids)
