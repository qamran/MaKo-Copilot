import json

from src.rag.bm25 import BM25Index, tokenize

# BM25's idf is 0 or negative for terms in half or more of the documents, so the corpus needs filler documents.
RECORDS = [
    {"id": "a:0", "text": "APERAK Fehlercode Z29 Erforderliche Angabe fehlt", "metadata": {"message_type": "APERAK", "chunk_id": "a:0"}},
    {"id": "a:1", "text": "APERAK Fehlercode Z35 Format nicht eingehalten", "metadata": {"message_type": "APERAK", "chunk_id": "a:1"}},
    {"id": "u:0", "text": "UTILMD Prüfidentifikator 55001 Anmeldung", "metadata": {"message_type": "UTILMD", "chunk_id": "u:0"}},
    {"id": "u:1", "text": "UTILMD Anmeldung Stammdaten", "metadata": {"message_type": "UTILMD", "chunk_id": "u:1"}},
    {"id": "g:0", "text": "Lieferbeginn Anmeldung beim Netzbetreiber", "metadata": {"chunk_id": "g:0"}},
    {"id": "f:0", "text": "MaBiS Bilanzkreis Zeitreihe", "metadata": {"chunk_id": "f:0"}},
    {"id": "f:1", "text": "Zählerstand Ablesung Turnus", "metadata": {"chunk_id": "f:1"}},
    {"id": "f:2", "text": "Messlokation Gerät Einbau", "metadata": {"chunk_id": "f:2"}},
    {"id": "f:3", "text": "Werktag Feiertag Bundesland", "metadata": {"chunk_id": "f:3"}},
]


def test_tokenize_keeps_codes_and_lowercases():
    assert tokenize("Fehler Z29 im E_0003, Prüfi 55001") == ["fehler", "z29", "im", "e_0003", "prüfi", "55001"]


def test_exact_code_ranks_first():
    hits = BM25Index(RECORDS).search("Was bedeutet Z29?", k=3)
    assert hits[0].chunk_id == "a:0"
    assert hits[0].score > 0


def test_where_filters_on_metadata():
    index = BM25Index(RECORDS)
    assert {h.chunk_id for h in index.search("Anmeldung", k=5)} == {"u:0", "u:1", "g:0"}
    assert {h.chunk_id for h in index.search("Anmeldung", k=5, where={"message_type": "UTILMD"})} == {"u:0", "u:1"}


def test_no_overlap_returns_nothing():
    assert BM25Index(RECORDS).search("Brot backen", k=5) == []
    assert BM25Index(RECORDS).search("   ", k=5) == []


def test_load_reads_jsonl_and_tolerates_missing_file(tmp_path):
    path = tmp_path / "chunks.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in RECORDS) + "\n", encoding="utf-8")
    assert BM25Index.load(path).search("Z35", k=1)[0].chunk_id == "a:1"
    assert BM25Index.load(tmp_path / "missing.jsonl").search("Z35", k=1) == []
