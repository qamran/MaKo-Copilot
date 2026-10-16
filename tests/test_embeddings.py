import numpy as np

from src.rag.embeddings import E5Embeddings


class RecordingEncoder:
    def __init__(self):
        self.calls = []

    def encode(self, texts, normalize_embeddings, batch_size, show_progress_bar):
        self.calls.append((list(texts), normalize_embeddings))
        return np.array([[1.0, 0.0] for _ in texts])


def test_documents_and_queries_get_e5_prefixes():
    encoder = RecordingEncoder()
    emb = E5Embeddings("unused", encoder=encoder)

    docs = emb.embed_documents(["Text A", "Text B"])
    query = emb.embed_query("Frage")

    assert encoder.calls[0] == (["passage: Text A", "passage: Text B"], True)
    assert encoder.calls[1] == (["query: Frage"], True)
    assert docs == [[1.0, 0.0], [1.0, 0.0]]
    assert query == [1.0, 0.0]


class FakeEmbeddingsAPI:
    def __init__(self, provider="Nebius"):
        self.calls, self.provider = [], provider

    def create(self, **kwargs):
        from types import SimpleNamespace

        self.calls.append(kwargs)
        data = [SimpleNamespace(index=i, embedding=[float(i), 1.0]) for i, _ in enumerate(kwargs["input"])]
        return SimpleNamespace(data=list(reversed(data)), model_extra={"provider": self.provider})


def fake_client(provider="Nebius"):
    from types import SimpleNamespace

    return SimpleNamespace(embeddings=FakeEmbeddingsAPI(provider))


def test_documents_are_batched_unprefixed_and_pinned_to_zero_retention_providers():
    from src.rag.embeddings import PROVIDER_ROUTING, OpenRouterEmbeddings

    client = fake_client()
    emb = OpenRouterEmbeddings("qwen/qwen3-embedding-8b", api_key="k", client=client, batch=2)

    vectors = emb.embed_documents(["a", "b", "c"])

    assert [c["input"] for c in client.embeddings.calls] == [["a", "b"], ["c"]]
    assert all(c["extra_body"] == {"provider": PROVIDER_ROUTING} for c in client.embeddings.calls)
    assert all(c["model"] == "qwen/qwen3-embedding-8b" for c in client.embeddings.calls)
    assert vectors == [[0.0, 1.0], [1.0, 1.0], [0.0, 1.0]]  # each batch reordered by index


def test_queries_get_the_qwen_instruction():
    from src.rag.embeddings import QWEN_QUERY, OpenRouterEmbeddings

    client = fake_client()
    OpenRouterEmbeddings("qwen/qwen3-embedding-8b", api_key="k", client=client).embed_query("Frist?")
    assert client.embeddings.calls[0]["input"] == [QWEN_QUERY.format(query="Frist?")]
    assert QWEN_QUERY.startswith("Instruct: ") and "\nQuery:" in QWEN_QUERY


def test_a_response_from_another_provider_fails_closed():
    import pytest

    from src.rag.embeddings import OpenRouterEmbeddings

    emb = OpenRouterEmbeddings("qwen/qwen3-embedding-8b", api_key="k", client=fake_client("SiliconFlow"))
    with pytest.raises(RuntimeError, match="SiliconFlow"):
        emb.embed_documents(["licensed text"])


def test_empty_input_makes_no_call():
    from src.rag.embeddings import OpenRouterEmbeddings

    client = fake_client()
    assert OpenRouterEmbeddings("qwen/qwen3-embedding-8b", api_key="k", client=client).embed_documents([]) == []
    assert client.embeddings.calls == []


def test_allowed_providers_match_the_routing_pin():
    from src.rag.embeddings import ALLOWED_PROVIDERS, PROVIDER_ROUTING

    assert [p.lower() for p in ALLOWED_PROVIDERS] == PROVIDER_ROUTING["order"]
    assert PROVIDER_ROUTING["allow_fallbacks"] is False and PROVIDER_ROUTING["data_collection"] == "deny"
    assert PROVIDER_ROUTING["zdr"] is True  # D0: zero-data-retention endpoints only, enforced by OpenRouter
