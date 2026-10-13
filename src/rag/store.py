"""The persistent Chroma collection holding the knowledge base."""

from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings

from src.config import Settings, get_settings

COLLECTION = "mako_kb"


def open_store(
    settings: Settings | None = None,
    embeddings: Embeddings | None = None,
    persist_dir: Path | None = None,
) -> Chroma:
    if embeddings is None or persist_dir is None:
        s = settings or get_settings()
        if embeddings is None:
            from src.rag.embeddings import E5Embeddings

            embeddings = E5Embeddings(s.embedding_model)
        persist_dir = persist_dir or s.vectorstore_dir / "chroma"
    return Chroma(
        collection_name=COLLECTION,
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
