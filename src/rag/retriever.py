"""Retrieval: vector search, BM25, metadata filters, reciprocal rank fusion and optional model-backed hooks.

search() runs the full pipeline of spec §5. retrieve() is the plain vector search of Phase 2.
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from langchain_core.vectorstores import VectorStore

from src.errors import describe_error
from src.rag.bm25 import BM25Index

MAX_QUERIES = 4
MAX_POOL = 32  # Jev grades at most 32 passages per request (grading.MAX_PASSAGES; grading imports this module)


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
    pool: int = 15  # fused candidates Jev grades before the best k are kept
    per_list: int = 3  # top hits of every single list that join the candidates; 0 = RRF pool only
    per_step: int = 2  # pieces of one process step allowed in the result; 0 = no cap


@dataclass
class RetrievalSteps:
    queries: list[str]
    filters: dict
    fallback_used: bool = False
    vector_hits: int = 0
    bm25_hits: int = 0
    grades: dict[str, float] = field(default_factory=dict)
    dropped_by_grade: int = 0
    candidates: int = 0
    capped_by_step: int = 0
    rrf_ranks: list[int] = field(default_factory=list)  # RRF rank of each returned passage, in result order
    rewrite_error: str | None = None
    grading_error: str | None = None
    vector_error: str | None = None  # embedding call failed (e.g. OpenRouter down): BM25 only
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


def _chunk_id(chunk: ScoredChunk) -> str:
    return chunk.metadata.get("chunk_id") or chunk.text[:80]


def _remember(pool: dict[str, ScoredChunk], chunk: ScoredChunk) -> str:
    chunk_id = _chunk_id(chunk)
    if chunk_id not in pool or chunk.score > pool[chunk_id].score:
        pool[chunk_id] = chunk
    return chunk_id


def _fused(steps: RetrievalSteps, kb: VectorStore, bm25: BM25Index, filters: Filters | None, depth: int, hybrid: bool,
           min_score: float) -> tuple[dict[str, ScoredChunk], list[list[str]]]:
    """Every hit of every query and method (by chunk id) and the ranked id list per query and method, `depth` deep."""
    pool: dict[str, ScoredChunk] = {}
    lists: list[list[str]] = []
    steps.vector_hits = steps.bm25_hits = 0
    where = filters.where() if filters else None
    for query in steps.queries:
        if steps.vector_error is None:
            try:
                found = vector_hits(query, kb, k=depth, where=where, min_score=min_score)
            except Exception as error:  # remote embeddings can fail; keyword search still answers (#53)
                steps.vector_error = describe_error(error)
                found = []
            steps.vector_hits += len(found)
            lists.append([_remember(pool, c) for c in found])
        if hybrid or steps.vector_error:  # without vectors, keywords are all that is left (#53)
            keyword = bm25.search(query, k=depth, where=filters.as_dict() if filters else None)
            steps.bm25_hits += len(keyword)
            lists.append([_remember(pool, ScoredChunk(h.text, h.metadata, 0.0)) for h in keyword])
    return pool, lists


def _ranked(hits: tuple[dict[str, ScoredChunk], list[list[str]]], depth: int) -> list[ScoredChunk]:
    """The hits sorted by RRF over each list cut to `depth`: a shallower cut gives the fusion without grading."""
    pool, lists = hits
    fused = rrf([ranked[:depth] for ranked in lists])
    order = sorted(fused, key=lambda chunk_id: fused[chunk_id], reverse=True)
    return [replace(pool[chunk_id], rrf=round(fused[chunk_id], 5)) for chunk_id in order]


def _candidates(ranked: list[ScoredChunk], lists: list[list[str]], pool_size: int, per_list: int) -> list[ScoredChunk]:
    """The RRF top pool_size, plus each list's top per_list hits that fusion ranked lower: a passage only BM25 finds
    can be outvoted by chunks that every rewritten query finds (#51). Never more than Jev grades in one request."""
    strong = {chunk_id for ids in lists for chunk_id in ids[:per_list]}
    extra = [c for c in ranked[pool_size:] if _chunk_id(c) in strong]
    return (ranked[:pool_size] + extra)[:MAX_POOL]


def step_key(chunk: ScoredChunk) -> tuple[str, str, str] | None:
    """The process step a chunk belongs to. Chunker v6 opens every piece of a process-table row with the line
    'Nr. N · Aktion[ · Frist: …]' after the heading prefix; any other chunk has no step. Rows without an Nr. cell are
    not recognised and never capped."""
    _, blank, body = chunk.text.partition("\n\n")
    head = body.split("\n", 1)[0].strip() if blank else ""
    if not head.startswith("Nr. "):
        return None
    return chunk.metadata.get("file", ""), chunk.metadata.get("section", ""), head


def _cap_per_step(ranked: list[ScoredChunk], options: RetrievalOptions, steps: RetrievalSteps) -> list[ScoredChunk]:
    """The first k passages, with at most options.per_step pieces of one process step (one long step had 11 pieces)."""
    seen: Counter = Counter()
    kept: list[ScoredChunk] = []
    for chunk in ranked:
        if len(kept) == options.k:
            break
        key = step_key(chunk) if options.per_step > 0 else None
        if key is not None:
            seen[key] += 1
            if seen[key] > options.per_step:
                steps.capped_by_step += 1
                continue
        kept.append(chunk)
    return kept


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

    reranking = options.grade and grade is not None
    pool_size = min(max(options.pool, options.k), MAX_POOL)
    # Grading looks deeper into each list: the answer to a deadline question can sit at vector rank 15.
    depth = 2 * pool_size if reranking else 2 * options.k

    hits = _fused(steps, kb, bm25, active, depth, options.hybrid, options.min_score)
    if not hits[0] and active is not None:
        steps.fallback_used = True
        hits = _fused(steps, kb, bm25, None, depth, options.hybrid, options.min_score)
    ranked = fusion = _ranked(hits, depth)

    if reranking and ranked:
        candidates = _candidates(ranked, hits[1], pool_size, options.per_list)
        steps.candidates = len(candidates)
        try:
            grades = grade(question, candidates)
            if len(grades) != len(candidates):
                raise ValueError(f"grader returned {len(grades)} grades for {len(candidates)} passages")
            graded = [replace(c, grade=float(g)) for c, g in zip(candidates, grades)]
            steps.grades = {_chunk_id(c): round(c.grade, 3) for c in graded}
            kept = [c for c in graded if c.grade >= options.min_grade]
            steps.dropped_by_grade = len(graded) - len(kept)
            ranked = sorted(kept, key=lambda c: c.grade, reverse=True)  # stable: equal grades keep the RRF order
        except Exception as error:  # Jev unavailable: the fusion without grading, as if the toggle were off
            steps.grading_error = describe_error(error)
            ranked = fusion = _ranked(hits, 2 * options.k)
    else:
        steps.candidates = len(ranked)

    chunks = _cap_per_step(ranked, options, steps)
    rrf_rank = {_chunk_id(c): n for n, c in enumerate(fusion, start=1)}
    steps.rrf_ranks = [rrf_rank[_chunk_id(c)] for c in chunks]
    return RetrievalResult(chunks, steps)
