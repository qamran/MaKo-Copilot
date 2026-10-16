from types import SimpleNamespace

from src.rag.store import collection_name


def test_e5_keeps_its_collection_and_other_models_get_their_own():
    assert collection_name("intfloat/multilingual-e5-base") == "mako_kb"
    assert collection_name("qwen/qwen3-embedding-8b") == "mako_kb__qwen-qwen3-embedding-8b"


def test_factory_picks_the_backend_by_model_id(monkeypatch):
    from src.rag import embeddings

    key = SimpleNamespace(get_secret_value=lambda: "k")
    qwen = embeddings.make_embeddings(SimpleNamespace(embedding_model="qwen/qwen3-embedding-8b", openrouter_api_key=key))
    assert isinstance(qwen, embeddings.OpenRouterEmbeddings) and qwen.model == "qwen/qwen3-embedding-8b"
    monkeypatch.setattr(embeddings, "E5Embeddings", lambda name: ("e5", name))
    e5 = embeddings.make_embeddings(SimpleNamespace(embedding_model="intfloat/multilingual-e5-base", openrouter_api_key=key))
    assert e5 == ("e5", "intfloat/multilingual-e5-base")
