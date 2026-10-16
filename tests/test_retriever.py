from langchain_core.documents import Document

from src.rag.retriever import ScoredChunk, retrieve


def fill(kb, *texts):
    kb.add_documents([Document(page_content=t, metadata={"file": "f.pdf", "chunk_id": f"f.pdf:{i:05d}"}) for i, t in enumerate(texts)])
    return kb


def test_identical_text_scores_about_one(make_store):
    kb = fill(make_store(), "Anmeldung Lieferbeginn Frist", "APERAK UTILMD")
    (best, *_) = retrieve("Anmeldung Lieferbeginn Frist", kb, k=2)
    assert isinstance(best, ScoredChunk)
    assert best.text == "Anmeldung Lieferbeginn Frist"
    assert best.score > 0.99


def test_unrelated_text_scores_near_zero(make_store):
    kb = fill(make_store(), "APERAK UTILMD MSCONS")
    (only,) = retrieve("Werktag Feiertag", kb, k=1)
    assert only.score < 0.05


def test_results_are_sorted_and_thresholded(make_store):
    kb = fill(make_store(), "MaLo Anmeldung", "MaLo Anmeldung Frist Werktag", "APERAK")
    results = retrieve("MaLo Anmeldung Frist", kb, k=3, min_score=0.3)
    assert [r.text for r in results] == ["MaLo Anmeldung Frist Werktag", "MaLo Anmeldung"]
    assert results[0].score >= results[1].score


def test_blank_query_returns_nothing(make_store):
    kb = fill(make_store(), "MaLo")
    assert retrieve("   ", kb) == []


def test_metadata_is_passed_through(make_store):
    kb = fill(make_store(), "MaLo")
    (hit,) = retrieve("MaLo", kb, k=1)
    assert hit.metadata["chunk_id"] == "f.pdf:00000"


from dataclasses import replace

import pytest

from src.rag.retriever import Filters, RetrievalOptions, rrf, search

PLAIN = RetrievalOptions(multi_query=False, use_filters=True, hybrid=True, grade=False, k=4, min_score=0.3)


def test_rrf_rewards_documents_found_by_several_lists():
    fused = rrf([["a", "b"], ["b", "c"]])
    assert max(fused, key=fused.get) == "b"


def test_filters_build_chroma_where():
    assert Filters().where() is None
    assert Filters(message_type="APERAK").where() == {"message_type": "APERAK"}
    assert Filters(message_type="APERAK", doc_type="ahb").where() == {"$and": [{"message_type": "APERAK"}, {"doc_type": "ahb"}]}
    assert Filters(doc_type="ahb").as_dict() == {"doc_type": "ahb"}


def test_hybrid_finds_exact_code_the_vector_side_misses(make_corpus):
    # The first text needs a vocabulary word: KeywordEmbeddings maps vocabulary-free texts to the same vector.
    kb, bm25 = make_corpus(("APERAK Fehlercode Z29 Angabe fehlt", {"message_type": "APERAK"}), ("MaLo Anmeldung Frist", {}), ("Werktag Feiertag", {}))
    with_bm25 = search("Z29", kb, bm25, Filters(), PLAIN)
    without = search("Z29", kb, bm25, Filters(), replace(PLAIN, hybrid=False))
    assert [c.text for c in with_bm25.chunks] == ["APERAK Fehlercode Z29 Angabe fehlt"]
    assert with_bm25.steps.bm25_hits == 1
    assert without.chunks == []


def test_filters_restrict_both_sides(make_corpus):
    kb, bm25 = make_corpus(("APERAK Anmeldung Frist", {"message_type": "APERAK"}), ("UTILMD Anmeldung Frist", {"message_type": "UTILMD"}))
    result = search("Anmeldung Frist", kb, bm25, Filters(message_type="APERAK"), PLAIN)
    assert [c.metadata["message_type"] for c in result.chunks] == ["APERAK"]
    assert result.steps.filters == {"message_type": "APERAK"}
    assert not result.steps.fallback_used


def test_filters_can_be_switched_off(make_corpus):
    kb, bm25 = make_corpus(("APERAK Anmeldung Frist", {"message_type": "APERAK"}), ("UTILMD Anmeldung Frist", {"message_type": "UTILMD"}))
    result = search("Anmeldung Frist", kb, bm25, Filters(message_type="APERAK"), replace(PLAIN, use_filters=False))
    assert len(result.chunks) == 2
    assert result.steps.filters == {}


def test_zero_hits_with_filters_falls_back_to_unfiltered(make_corpus):
    kb, bm25 = make_corpus(("Lieferbeginn Anmeldung Frist", {"message_type": "UTILMD"}))
    result = search("Anmeldung Frist", kb, bm25, Filters(message_type="MSCONS"), PLAIN)
    assert result.steps.fallback_used
    assert len(result.chunks) == 1


def test_rewrites_add_queries_and_hits(make_corpus):
    kb, bm25 = make_corpus(("Werktag Feiertag", {}), ("MaLo Anmeldung", {}))
    opts = replace(PLAIN, multi_query=True)
    result = search("MaLo Anmeldung", kb, bm25, Filters(), opts, rewrite=lambda q: ["Werktag Feiertag", " ", "MaLo Anmeldung"])
    assert result.steps.queries == ["MaLo Anmeldung", "Werktag Feiertag"]
    assert {c.text for c in result.chunks} == {"Werktag Feiertag", "MaLo Anmeldung"}


def test_failing_rewrite_is_recorded_and_search_continues(make_corpus):
    kb, bm25 = make_corpus(("MaLo Anmeldung", {}))

    def boom(q):
        raise TimeoutError("helper timed out")

    opts = replace(PLAIN, multi_query=True)
    result = search("MaLo Anmeldung", kb, bm25, Filters(), opts, rewrite=boom)
    assert "helper timed out" in result.steps.rewrite_error
    assert len(result.chunks) == 1


def test_grades_drop_irrelevant_passages(make_corpus):
    kb, bm25 = make_corpus(("MaLo Anmeldung Frist", {}), ("MaLo Anmeldung", {}))
    opts = replace(PLAIN, grade=True, min_grade=1.5)
    result = search("MaLo Anmeldung Frist", kb, bm25, Filters(), opts, grade=lambda q, chunks: [2.9, 0.3][: len(chunks)])
    assert [c.text for c in result.chunks] == ["MaLo Anmeldung Frist"]
    assert result.chunks[0].grade == pytest.approx(2.9)
    assert result.steps.dropped_by_grade == 1
    assert sorted(result.steps.grades.values()) == [0.3, 2.9]


def test_failing_grader_keeps_passages_and_records_error(make_corpus):
    kb, bm25 = make_corpus(("MaLo Anmeldung", {}))

    def boom(q, chunks):
        raise ConnectionError("Unable to connect to the TypeSafe API.")

    opts = replace(PLAIN, grade=True)
    result = search("MaLo Anmeldung", kb, bm25, Filters(), opts, grade=boom)
    assert "TypeSafe" in result.steps.grading_error
    assert len(result.chunks) == 1


def test_grader_returning_too_few_grades_is_recorded_not_silently_dropped(make_corpus):
    kb, bm25 = make_corpus(("MaLo Anmeldung Frist", {}), ("MaLo Anmeldung", {}))
    opts = replace(PLAIN, grade=True)
    result = search("MaLo Anmeldung Frist", kb, bm25, Filters(), opts, grade=lambda q, chunks: [2.9])
    assert "grades" in result.steps.grading_error
    assert len(result.chunks) == 2


def test_steps_remember_whether_hybrid_was_on(make_corpus):
    kb, bm25 = make_corpus(("MaLo Anmeldung", {}))
    assert search("MaLo", kb, bm25, Filters(), PLAIN).steps.hybrid is True
    assert search("MaLo", kb, bm25, Filters(), replace(PLAIN, hybrid=False)).steps.hybrid is False


def test_provider_errors_in_rag_steps_are_friendly_not_raw(make_corpus):
    """Final review minor M4: the RAG-steps panel showed the provider's raw error message."""
    import httpx
    import openai

    from src.errors import KEY

    kb, bm25 = make_corpus(("MaLo Anmeldung", {}))
    request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")

    def boom(q):
        raise openai.AuthenticationError(message="invalid key sk-or-v1-secret", response=httpx.Response(401, request=request), body=None)

    result = search("MaLo Anmeldung", kb, bm25, Filters(), replace(PLAIN, multi_query=True), rewrite=boom)
    assert result.steps.rewrite_error == KEY
    assert "sk-or" not in result.steps.rewrite_error


def malo_corpus(make_corpus, n):
    return make_corpus(*[(f"MaLo Anmeldung Frist {i}", {}) for i in range(n)])


def rrf_order(kb, bm25, k):
    return [c.text for c in search("MaLo Anmeldung Frist", kb, bm25, Filters(), replace(PLAIN, k=k)).chunks]


def by_text(grades: dict[str, float], default: float = 1.0):
    return lambda q, chunks: [grades.get(c.text, default) for c in chunks]


def test_grades_reorder_the_result(make_corpus):
    kb, bm25 = malo_corpus(make_corpus, 3)
    a, b, c = rrf_order(kb, bm25, 3)
    opts = replace(PLAIN, grade=True, k=3, min_grade=0.4)
    result = search("MaLo Anmeldung Frist", kb, bm25, Filters(), opts, grade=by_text({a: 0.5, b: 2.9, c: 1.2}))
    assert [x.text for x in result.chunks] == [b, c, a]
    assert result.steps.rrf_ranks == [2, 3, 1]


def test_equal_grades_keep_the_rrf_order(make_corpus):
    kb, bm25 = malo_corpus(make_corpus, 4)
    opts = replace(PLAIN, grade=True, k=4)
    result = search("MaLo Anmeldung Frist", kb, bm25, Filters(), opts, grade=by_text({}, default=2.0))
    assert [x.text for x in result.chunks] == rrf_order(kb, bm25, 4)


def test_wider_pool_lets_a_low_rrf_candidate_win(make_corpus):
    kb, bm25 = malo_corpus(make_corpus, 4)
    fourth = rrf_order(kb, bm25, 4)[-1]
    opts = replace(PLAIN, grade=True, k=2, pool=4)
    result = search("MaLo Anmeldung Frist", kb, bm25, Filters(), opts, grade=by_text({fourth: 3.0}))
    assert result.chunks[0].text == fourth
    assert len(result.chunks) == 2
    assert result.steps.candidates == 4
    assert len(result.steps.grades) == 4


def test_without_grading_the_result_is_the_rrf_top_k(make_corpus):
    kb, bm25 = malo_corpus(make_corpus, 4)
    result = search("MaLo Anmeldung Frist", kb, bm25, Filters(), replace(PLAIN, k=2))
    assert [x.text for x in result.chunks] == rrf_order(kb, bm25, 4)[:2]
    assert result.steps.rrf_ranks == [1, 2]


def test_grader_error_returns_rrf_top_k_not_the_pool(make_corpus):
    kb, bm25 = malo_corpus(make_corpus, 5)

    def boom(q, chunks):
        raise ConnectionError("Unable to connect to the TypeSafe API.")

    opts = replace(PLAIN, grade=True, k=2, pool=5)
    result = search("MaLo Anmeldung Frist", kb, bm25, Filters(), opts, grade=boom)
    assert [x.text for x in result.chunks] == rrf_order(kb, bm25, 5)[:2]
    assert "TypeSafe" in result.steps.grading_error


def test_fewer_candidates_than_k(make_corpus):
    kb, bm25 = malo_corpus(make_corpus, 2)
    opts = replace(PLAIN, grade=True, k=6)
    result = search("MaLo Anmeldung Frist", kb, bm25, Filters(), opts, grade=by_text({}, default=2.0))
    assert len(result.chunks) == 2
    assert result.steps.candidates == 2


def test_pool_is_at_least_k_and_at_most_jev_limit(make_corpus):
    from src.rag.retriever import MAX_POOL

    kb, bm25 = malo_corpus(make_corpus, 40)
    seen = []

    def count(q, chunks):
        seen.append(len(chunks))
        return [2.0] * len(chunks)

    search("MaLo Anmeldung Frist", kb, bm25, Filters(), replace(PLAIN, grade=True, k=12, pool=3, per_list=0), grade=count)
    search("MaLo Anmeldung Frist", kb, bm25, Filters(), replace(PLAIN, grade=True, k=6, pool=100, per_list=0), grade=count)
    assert seen == [12, MAX_POOL]


def piece(nr, text, section="2.1.2 SD: Lieferbeginn", file="gpke.pdf"):
    return (f"GPKE Teil 2 › {section}\n\nNr. {nr} · Anmeldung Frist\n{text}", {"file": file, "section": section})


def test_step_key_reads_the_row_head_line():
    from src.rag.retriever import ScoredChunk, step_key

    text, meta = piece(1, "MaLo Werktag")
    assert step_key(ScoredChunk(text, meta, 0.9)) == ("gpke.pdf", "2.1.2 SD: Lieferbeginn", "Nr. 1 · Anmeldung Frist")
    assert step_key(ScoredChunk("GPKE › Fristen\n\nMaLo Anmeldung", {"file": "gpke.pdf"}, 0.9)) is None
    assert step_key(ScoredChunk("Nr. 1 · ohne Präfix", {}, 0.9)) is None


def test_cap_keeps_two_pieces_per_step_and_fills_with_the_next(make_corpus):
    rows = [piece(1, "MaLo Werktag a"), piece(1, "MaLo Werktag b"), piece(1, "MaLo Werktag c")]
    kb, bm25 = make_corpus(*rows, piece(2, "MaLo Werktag d"))
    opts = replace(PLAIN, grade=True, k=3, per_step=2)
    result = search("MaLo Anmeldung Frist Werktag", kb, bm25, Filters(), opts, grade=by_text({t: 3.0 for t, _ in rows}))
    heads = [x.text.split("\n")[2] for x in result.chunks]
    assert heads.count("Nr. 1 · Anmeldung Frist") == 2
    assert heads[-1] == "Nr. 2 · Anmeldung Frist"
    assert result.steps.capped_by_step == 1


def test_same_head_line_in_other_sections_is_another_step(make_corpus):
    kb, bm25 = make_corpus(piece(1, "MaLo a"), piece(1, "MaLo b"), piece(1, "MaLo c", section="2.2.2 SD: Lieferende"),
                           piece(1, "MaLo d", file="wim.pdf"))
    result = search("MaLo Anmeldung Frist", kb, bm25, Filters(), replace(PLAIN, k=4, per_step=1))
    assert len(result.chunks) == 3
    assert result.steps.capped_by_step == 1


def test_prose_is_never_capped_and_zero_disables_the_cap(make_corpus):
    prose = make_corpus(*[(f"GPKE › Fristen\n\nMaLo Anmeldung Frist {i}", {"file": "g.pdf", "section": "s"}) for i in range(3)])
    assert len(search("MaLo Anmeldung Frist", *prose, Filters(), replace(PLAIN, k=3, per_step=1)).chunks) == 3
    rows = make_corpus(piece(1, "MaLo a"), piece(1, "MaLo b"), piece(1, "MaLo c"))
    assert len(search("MaLo Anmeldung Frist", *rows, Filters(), replace(PLAIN, k=3, per_step=0)).chunks) == 3


class RankedStore:
    """Vector store and BM25 stand-in that return fixed rankings per query, cut to the requested depth."""

    def __init__(self, rankings: dict[str, list[str]]):
        self.rankings = rankings

    def similarity_search_with_score(self, query, k, filter=None):
        from langchain_core.documents import Document

        return [(Document(page_content=cid, metadata={"chunk_id": cid}), 0.1) for cid in self.rankings[query][:k]]

    def search(self, query, k, where=None):
        return []


def test_grader_error_fuses_at_todays_depth_not_the_pool_depth():
    """Final review: on a Jev error the wider fetch let B (rank 5 in two lists) outvote today's top hits A and D."""
    fill = [f"x{i}" for i in range(30)]
    store = RankedStore({"q1": ["A", "C", "x1", "x2", "B", *fill], "q2": ["D", "E", "y1", "y2", "B", *fill]})

    def boom(q, chunks):
        raise ConnectionError("Unable to connect to the TypeSafe API.")

    opts = replace(PLAIN, multi_query=True, hybrid=False, grade=True, k=2, pool=10)
    failed = search("q1", store, store, Filters(), opts, rewrite=lambda q: ["q2"], grade=boom)
    without = search("q1", store, store, Filters(), replace(opts, grade=False), rewrite=lambda q: ["q2"])
    assert [c.text for c in without.chunks] == ["A", "D"]
    assert [c.text for c in failed.chunks] == ["A", "D"]
    assert failed.steps.rrf_ranks == [1, 2]


def test_a_top_hit_of_one_list_is_graded_even_outside_the_rrf_pool():
    """#51: a BM25 rank-3 passage lost to chunks that every rewritten query finds."""
    store = RankedStore({"q1": ["f1", "f2", "X", "f3"], "q2": ["f1", "f2", "f3", "f4"]})
    seen = []

    def grade(q, chunks):
        seen.append([c.text for c in chunks])
        return [3.0 if c.text == "X" else 1.0 for c in chunks]

    opts = replace(PLAIN, multi_query=True, hybrid=False, grade=True, k=2, pool=2, per_list=3)
    result = search("q1", store, store, Filters(), opts, rewrite=lambda q: ["q2"], grade=grade)
    assert seen == [["f1", "f2", "f3", "X"]]  # RRF top 2, then the other top-3 hits in RRF order
    assert result.chunks[0].text == "X"
    assert result.steps.candidates == 4


def test_per_list_zero_keeps_the_plain_rrf_pool():
    store = RankedStore({"q1": ["f1", "f2", "X", "f3"], "q2": ["f1", "f2", "f3", "f4"]})
    seen = []
    opts = replace(PLAIN, multi_query=True, hybrid=False, grade=True, k=2, pool=2, per_list=0)
    search("q1", store, store, Filters(), opts, rewrite=lambda q: ["q2"],
           grade=lambda q, chunks: seen.append(len(chunks)) or [1.0] * len(chunks))
    assert seen == [2]


def test_list_top_hits_never_push_the_pool_past_jev_limit():
    from src.rag.retriever import MAX_POOL

    store = RankedStore({f"q{n}": [f"{n}-{i}" for i in range(40)] for n in range(4)})
    seen = []
    opts = replace(PLAIN, multi_query=True, hybrid=False, grade=True, k=6, pool=15, per_list=10)
    search("q0", store, store, Filters(), opts, rewrite=lambda q: ["q1", "q2", "q3"],
           grade=lambda q, chunks: seen.append(len(chunks)) or [1.0] * len(chunks))
    assert seen == [MAX_POOL]


class FailingStore(RankedStore):
    def __init__(self):
        super().__init__({})
        self.calls = 0

    def similarity_search_with_score(self, query, k, filter=None):
        self.calls += 1
        raise ConnectionError("Unable to reach OpenRouter.")


def test_embedding_failure_falls_back_to_bm25_and_is_recorded(make_corpus):
    """#53: with remote embeddings, an OpenRouter outage must not take the whole search down."""
    # BM25 needs other documents for a positive IDF, as in test_hybrid_finds_exact_code_the_vector_side_misses
    _, bm25 = make_corpus(("APERAK Fehlercode Z29 Angabe fehlt", {}), ("MaLo Anmeldung Frist", {}), ("Werktag Feiertag", {}))
    store = FailingStore()
    opts = replace(PLAIN, multi_query=True)
    result = search("Z29", store, bm25, Filters(), opts, rewrite=lambda q: ["Z29 Fehlercode"])
    assert [c.text for c in result.chunks] == ["APERAK Fehlercode Z29 Angabe fehlt"]
    assert "OpenRouter" in result.steps.vector_error
    assert store.calls == 1  # one failure is enough; the other queries skip the vector side


def test_embedding_failure_uses_bm25_even_with_hybrid_off(make_corpus):
    """Final review 6.7: with the Hybrid toggle off, an OpenRouter outage returned no passages at all."""
    _, bm25 = make_corpus(("APERAK Fehlercode Z29 Angabe fehlt", {}), ("MaLo Anmeldung Frist", {}), ("Werktag Feiertag", {}))
    result = search("Z29", FailingStore(), bm25, Filters(), replace(PLAIN, hybrid=False))
    assert [c.text for c in result.chunks] == ["APERAK Fehlercode Z29 Angabe fehlt"]
    assert "OpenRouter" in result.steps.vector_error
