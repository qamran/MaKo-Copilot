"""Build the knowledge base: manifest → PDF pages → chunks → Chroma (+ chunks.jsonl for BM25).

Idempotent: unchanged files are skipped by SHA-256; changed files are re-indexed.
CLI: uv run python -m src.rag.ingest
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from langchain_chroma import Chroma

from src.rag.chunking import CHUNKER_VERSION, chunk_document
from src.rag.pdf import Page, pdf_to_pages, strip_repeated_lines
from src.rag.sources import SourceDoc
from src.rag.store import delete_file_chunks

BATCH = 500


@dataclass
class IngestReport:
    added_files: list[str] = field(default_factory=list)
    skipped_files: list[str] = field(default_factory=list)
    removed_files: list[str] = field(default_factory=list)
    chunks_added: int = 0


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state_entry(doc: SourceDoc, path: Path, embedding_model: str = "") -> dict[str, str]:
    """PDF hash plus a fingerprint that also changes with the manifest entry, the chunker or the embedding model (#52)."""
    pdf = file_sha256(path)
    fingerprint = hashlib.sha256(f"{pdf}|{doc.model_dump_json()}|{CHUNKER_VERSION}|{embedding_model}".encode()).hexdigest()
    return {"pdf": pdf, "fingerprint": fingerprint}


def export_chunks(kb: Chroma, chunks_path: Path) -> None:
    data = kb.get(include=["documents", "metadatas"])
    chunks_path.parent.mkdir(parents=True, exist_ok=True)
    with chunks_path.open("w", encoding="utf-8") as f:
        for id_, text, meta in sorted(zip(data["ids"], data["documents"], data["metadatas"])):
            f.write(json.dumps({"id": id_, "text": text, "metadata": meta}, ensure_ascii=False) + "\n")


def ingest(
    docs: list[SourceDoc],
    raw_dir: Path,
    kb: Chroma,
    state_path: Path,
    chunks_path: Path,
    to_pages: Callable[[Path], list[Page]] = pdf_to_pages,
    embedding_model: str = "",
) -> IngestReport:
    report = IngestReport()
    state: dict[str, dict[str, str] | str] = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}

    for file in sorted(set(state) - {d.file for d in docs}):
        delete_file_chunks(kb, file)
        del state[file]
        report.removed_files.append(file)

    for doc in docs:
        path = raw_dir / doc.file
        if not path.exists():
            raise FileNotFoundError(f"{path} is missing; download it with `uv run python -m src.rag.sources`")
        entry = state_entry(doc, path, embedding_model)
        previous = state.get(doc.file)
        if isinstance(previous, str) and previous == entry["pdf"]:
            # State written before fingerprints existed: the index matches this PDF, keep it.
            state[doc.file] = entry
            report.skipped_files.append(doc.file)
            continue
        if previous == entry:
            report.skipped_files.append(doc.file)
            continue
        delete_file_chunks(kb, doc.file)
        chunks = chunk_document(doc, strip_repeated_lines(to_pages(path)))
        for i in range(0, len(chunks), BATCH):
            batch = chunks[i : i + BATCH]
            kb.add_documents(batch, ids=[c.metadata["chunk_id"] for c in batch])
        state[doc.file] = entry
        report.added_files.append(doc.file)
        report.chunks_added += len(chunks)
        # Save after every file so an interrupted run resumes where it stopped.
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    export_chunks(kb, chunks_path)
    return report


def main() -> None:
    from src.config import settings_or_exit
    from src.rag.sources import load_manifest
    from src.rag.store import open_store

    settings = settings_or_exit()
    docs = load_manifest(settings.raw_dir / "manifest.yaml")
    kb = open_store(settings)
    report = ingest(
        docs,
        settings.raw_dir,
        kb,
        settings.vectorstore_dir / "index_state.json",
        settings.vectorstore_dir / "chunks.jsonl",
        embedding_model=settings.embedding_model,
    )
    print(
        f"indexed {len(report.added_files)} files ({report.chunks_added} chunks), "
        f"skipped {len(report.skipped_files)} unchanged, removed {len(report.removed_files)}"
    )


if __name__ == "__main__":
    main()
