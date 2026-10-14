"""Retrieval: vector search, BM25, metadata filters, reciprocal rank fusion and optional model-backed hooks.

search() runs the full pipeline of spec §5. retrieve() is the plain vector search of Phase 2.
"""

from collections.abc import Callable
from dataclasses import dataclass, field, replace

from langchain_core.vectorstores import VectorStore

from src.errors import describe_error
from src.rag.bm25 import BM25Index

MAX_QUERIES = 4


@dataclass(frozen=True)
class ScoredChunk:
    text: str
    metadata: dict
    score: float  # cosine similarity of the best vector hit; 0.0 for BM25-only hits
    rrf: float = 0.0
    grade: float | None = None


@dataclass(frozen=True)
class Filters:
    message_type: str | None = None
    doc_type: str | None = None
    format_version: str | None = None

    def as_dict(self) -> dict[str, str]:
        return {k: v for k, v in self.__dict__.items() if v}

    def where(self) -> dict | None:
        conditions = [{k: v} for k, v in self.as_dict().items()]
        if not conditions:
            return None
        return conditions[0] if len(conditions) == 1 else {"$and": conditions}


@dataclass(frozen=True)
class RetrievalOptions:
    multi_query: bool = True
    use_filters: bool = True
    hybrid: bool = True
    grade: bool = True
    k: int = 6
    min_score: float = 0.75
    min_grade: float = 0.9


@dataclass
class RetrievalSteps:
    queries: list[str]
    filters: dict
    fallback_used: bool = False
    vector_hits: int = 0
    bm25_hits: int = 0
    grades: dict[str, float] = field(default_factory=dict)
    dropped_by_grade: int = 0
    rewrite_error: str | None = None
    grading_error: str | None = None
    hybrid: bool = True


@dataclass
class RetrievalResult:
    chunks: list[ScoredChunk]
    steps: RetrievalSteps
    first_citation: int = 1  # number of the first passage as cited to the model; set by search_kb


def vector_hits(query: str, kb: VectorStore, k: int, where: dict | None = None, min_score: float = 0.0) -> list[ScoredChunk]:
    if not query.strip():
        return []
    hits = kb.similarity_search_with_score(query, k=k, filter=where)
    # The collection uses cosine space, so Chroma returns distance = 1 - cosine similarity.
    chunks = [ScoredChunk(doc.page_content, dict(doc.metadata), round(1.0 - distance, 4)) for doc, distance in hits]
    return sorted((c for c in chunks if c.score >= min_score), key=lambda c: c.score, reverse=True)


def retrieve(query: str, kb: VectorStore, k: int = 6, min_score: float = 0.0) -> list[ScoredChunk]:
    return vector_hits(query, kb, k, None, min_score)


def rrf(lists: list[list[str]], k: int = 60) -> dict[str, float]:
    scores: dict[str, float] = {}
    for ranked in lists:
        for rank, chunk_id in enumerate(ranked, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    return scores


def _remember(pool: dict[str, ScoredChunk], chunk: ScoredChunk) -> str:
    chunk_id = chunk.metadata.get("chunk_id") or chunk.text[:80]
    if chunk_id not in pool or chunk.score > pool[chunk_id].score:
        pool[chunk_id] = chunk
    return chunk_id


def _fused(steps: RetrievalSteps, kb: VectorStore, bm25: BM25Index, filters: Filters | None, options: RetrievalOptions) -> list[ScoredChunk]:
    pool: dict[str, ScoredChunk] = {}
    lists: list[list[str]] = []
    steps.vector_hits = steps.bm25_hits = 0
    where = filters.where() if filters else None
    for query in steps.queries:
        found = vector_hits(query, kb, k=options.k * 2, where=where, min_score=options.min_score)
        steps.vector_hits += len(found)
        lists.append([_remember(pool, c) for c in found])
        if options.hybrid:
            keyword = bm25.search(query, k=options.k * 2, where=filters.as_dict() if filters else None)
            steps.bm25_hits += len(keyword)
            lists.append([_remember(pool, ScoredChunk(h.text, h.metadata, 0.0)) for h in keyword])
    fused = rrf(lists)
    best = sorted(fused, key=lambda chunk_id: fused[chunk_id], reverse=True)[: options.k]
    return [replace(pool[chunk_id], rrf=round(fused[chunk_id], 5)) for chunk_id in best]


def search(
    question: str,
    kb: VectorStore,
    bm25: BM25Index,
    filters: Filters,
    options: RetrievalOptions,
    rewrite: Callable[[str], list[str]] | None = None,
    grade: Callable[[str, list[ScoredChunk]], list[float]] | None = None,
) -> RetrievalResult:
    active = filters if options.use_filters and filters.as_dict() else None
    steps = RetrievalSteps(queries=[question.strip()], filters=active.as_dict() if active else {}, hybrid=options.hybrid)

    if options.multi_query and rewrite:
        try:
            extra = rewrite(question)
        except Exception as error:  # model calls fail soft; the step is recorded
            steps.rewrite_error = describe_error(error)
            extra = []
        for query in (q.strip() for q in extra):
            if query and query not in steps.queries and len(steps.queries) < MAX_QUERIES:
                steps.queries.append(query)

    chunks = _fused(steps, kb, bm25, active, options)
    if not chunks and active is not None:
        steps.fallback_used = True
        chunks = _fused(steps, kb, bm25, None, options)

    if options.grade and grade and chunks:
        try:
            grades = grade(question, chunks)
            if len(grades) != len(chunks):
                raise ValueError(f"grader returned {len(grades)} grades for {len(chunks)} passages")
            graded = [replace(c, grade=float(g)) for c, g in zip(chunks, grades)]
            steps.grades = {c.metadata.get("chunk_id", c.text[:80]): round(c.grade, 3) for c in graded}
            kept = [c for c in graded if c.grade >= options.min_grade]
            steps.dropped_by_grade = len(graded) - len(kept)
            chunks = kept
        except Exception as error:  # Jev unavailable: keep the fused passages
            steps.grading_error = describe_error(error)

    return RetrievalResult(chunks, steps)
