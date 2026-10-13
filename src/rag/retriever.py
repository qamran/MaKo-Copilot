"""Vector retrieval with cosine scores. Phase 3 adds multi-query, filters, hybrid search and grading."""

from dataclasses import dataclass

from langchain_core.vectorstores import VectorStore


@dataclass(frozen=True)
class ScoredChunk:
    text: str
    metadata: dict
    score: float  # cosine similarity, 1.0 = identical


def retrieve(query: str, kb: VectorStore, k: int = 6, min_score: float = 0.0) -> list[ScoredChunk]:
    if not query.strip():
        return []
    hits = kb.similarity_search_with_score(query, k=k)
    # The collection uses cosine space, so Chroma returns distance = 1 - cosine similarity.
    chunks = [ScoredChunk(doc.page_content, dict(doc.metadata), round(1.0 - distance, 4)) for doc, distance in hits]
    return sorted((c for c in chunks if c.score >= min_score), key=lambda c: c.score, reverse=True)
