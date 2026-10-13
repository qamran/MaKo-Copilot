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
