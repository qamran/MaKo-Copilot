import json

from src.rag.ingest import ingest
from src.rag.pdf import Page
from src.rag.sources import SourceDoc
from src.rag.store import delete_file_chunks, is_empty


def doc(file: str) -> SourceDoc:
    return SourceDoc(file=file, title=file, doc_type="festlegung", source_url="https://example.org/x.pdf", licence="t")


def fake_pages(path):
    # The "PDF" is a text file; each line is one page.
    return [Page(i, line) for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1)]


def setup_raw(tmp_path, files: dict[str, str]):
    raw = tmp_path / "raw"
    raw.mkdir(exist_ok=True)
    for name, text in files.items():
        (raw / name).write_text(text, encoding="utf-8")
    return raw


def run(tmp_path, kb, docs, raw, **kwargs):
    return ingest(docs, raw, kb, tmp_path / "state.json", tmp_path / "chunks.jsonl", to_pages=fake_pages, **kwargs)


def test_first_run_indexes_all_files(tmp_path, make_store):
    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nMaLo Anmeldung", "b.pdf": "# B\nAPERAK UTILMD"})
    assert is_empty(kb)

    report = run(tmp_path, kb, [doc("a.pdf"), doc("b.pdf")], raw)

    assert report.added_files == ["a.pdf", "b.pdf"]
    assert report.chunks_added == 2
    assert not is_empty(kb)
    lines = (tmp_path / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
    assert sorted(json.loads(l)["id"] for l in lines) == ["a.pdf:00000", "b.pdf:00000"]


def test_rerun_without_changes_adds_nothing(tmp_path, make_store):
    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nMaLo Anmeldung"})
    run(tmp_path, kb, [doc("a.pdf")], raw)

    report = run(tmp_path, kb, [doc("a.pdf")], raw)

    assert report.added_files == []
    assert report.skipped_files == ["a.pdf"]
    assert len(kb.get()["ids"]) == 1


def test_changed_file_replaces_its_chunks(tmp_path, make_store):
    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nalt"})
    run(tmp_path, kb, [doc("a.pdf")], raw)
    setup_raw(tmp_path, {"a.pdf": "# A\nneu"})

    report = run(tmp_path, kb, [doc("a.pdf")], raw)

    assert report.added_files == ["a.pdf"]
    texts = kb.get()["documents"]
    assert len(texts) == 1 and "neu" in texts[0]


def test_file_removed_from_manifest_loses_its_chunks(tmp_path, make_store):
    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nMaLo", "b.pdf": "# B\nMeLo"})
    run(tmp_path, kb, [doc("a.pdf"), doc("b.pdf")], raw)

    report = run(tmp_path, kb, [doc("a.pdf")], raw)

    assert report.removed_files == ["b.pdf"]
    assert {m["file"] for m in kb.get()["metadatas"]} == {"a.pdf"}


def test_missing_pdf_names_the_fix(tmp_path, make_store):
    import pytest

    kb = make_store()
    raw = setup_raw(tmp_path, {})
    with pytest.raises(FileNotFoundError, match="src.rag.sources"):
        run(tmp_path, kb, [doc("a.pdf")], raw)


def test_delete_file_chunks_counts(tmp_path, make_store):
    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nMaLo"})
    run(tmp_path, kb, [doc("a.pdf")], raw)
    assert delete_file_chunks(kb, "a.pdf") == 1
    assert delete_file_chunks(kb, "a.pdf") == 0


def test_manifest_change_reindexes(tmp_path, make_store):
    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nMaLo"})
    run(tmp_path, kb, [doc("a.pdf")], raw)
    renamed = doc("a.pdf").model_copy(update={"title": "Neuer Titel"})

    report = run(tmp_path, kb, [renamed], raw)

    assert report.added_files == ["a.pdf"]
    assert {m["title"] for m in kb.get()["metadatas"]} == {"Neuer Titel"}


def test_chunker_version_change_reindexes(tmp_path, make_store, monkeypatch):
    from src.rag import ingest as ingest_module

    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nMaLo"})
    run(tmp_path, kb, [doc("a.pdf")], raw)
    monkeypatch.setattr(ingest_module, "CHUNKER_VERSION", "test-next")

    assert run(tmp_path, kb, [doc("a.pdf")], raw).added_files == ["a.pdf"]


def test_old_state_format_is_migrated_without_reindex(tmp_path, make_store):
    from src.rag.ingest import file_sha256

    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nMaLo"})
    run(tmp_path, kb, [doc("a.pdf")], raw)
    (tmp_path / "state.json").write_text(json.dumps({"a.pdf": file_sha256(raw / "a.pdf")}), encoding="utf-8")

    report = run(tmp_path, kb, [doc("a.pdf")], raw)

    assert report.skipped_files == ["a.pdf"]
    state = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert set(state["a.pdf"]) == {"pdf", "fingerprint"}


def test_embedding_model_change_reindexes_and_same_model_skips(tmp_path, make_store):
    """#52 (final review M3): a new EMBEDDING_MODEL skipped every file as unchanged and kept the old vectors."""
    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nMaLo"})
    run(tmp_path, kb, [doc("a.pdf")], raw, embedding_model="intfloat/multilingual-e5-base")

    assert run(tmp_path, kb, [doc("a.pdf")], raw, embedding_model="intfloat/multilingual-e5-base").skipped_files == ["a.pdf"]
    assert run(tmp_path, kb, [doc("a.pdf")], raw, embedding_model="qwen/qwen3-embedding-8b").added_files == ["a.pdf"]
    assert run(tmp_path, kb, [doc("a.pdf")], raw, embedding_model="intfloat/multilingual-e5-base").added_files == ["a.pdf"]
