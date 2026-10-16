"""Embedding backends: local multilingual-e5 (prefixes 'query: ' / 'passage: ') and Qwen3 via OpenRouter."""

from langchain_core.embeddings import Embeddings


class E5Embeddings(Embeddings):
    def __init__(self, model_name: str, encoder=None):
        if encoder is None:
            from sentence_transformers import SentenceTransformer  # heavy import, deferred

            encoder = SentenceTransformer(model_name)
        self._encoder = encoder

    def _encode(self, texts: list[str]) -> list[list[float]]:
        vectors = self._encoder.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False)
        return [list(map(float, v)) for v in vectors]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._encode([f"passage: {t}" for t in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._encode([f"query: {text}"])[0]


# Qwen3-Embedding: queries carry a one-line task instruction (English, per the model card); documents get none.
QWEN_QUERY = "Instruct: Given a question about German energy-market communication, retrieve passages that answer it\nQuery:{query}"
# Zero data retention only (D0, revised by the user 2026-10-16). SiliconFlow also serves Qwen 8B with ZDR, but
# fp8-quantized: passages and questions must come from the same weights, so it is left out.
PROVIDER_ROUTING = {"order": ["nebius", "deepinfra"], "allow_fallbacks": False, "data_collection": "deny", "zdr": True}
ALLOWED_PROVIDERS = ("Nebius", "DeepInfra")


class OpenRouterEmbeddings(Embeddings):
    """Embeddings through OpenRouter's OpenAI-compatible /embeddings endpoint, pinned to zero-retention providers.
    A response from any other provider raises, so licensed text never lands in the store from an unvetted host."""

    def __init__(self, model: str, api_key: str, client=None, batch: int = 64):
        if client is None:
            from openai import OpenAI

            client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key, max_retries=3, timeout=60)
        self.model, self._client, self._batch = model, client, batch

    def _embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self._batch):
            response = self._client.embeddings.create(
                model=self.model, input=texts[i : i + self._batch], extra_body={"provider": PROVIDER_ROUTING}
            )
            provider = (getattr(response, "model_extra", None) or {}).get("provider")
            if provider not in ALLOWED_PROVIDERS:
                raise RuntimeError(f"embedding served by {provider!r}, not a pinned zero-retention provider")
            vectors.extend(list(item.embedding) for item in sorted(response.data, key=lambda item: item.index))
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(list(texts))

    def embed_query(self, text: str) -> list[float]:
        return self._embed([QWEN_QUERY.format(query=text)])[0]


def make_embeddings(settings) -> Embeddings:
    """e5 runs locally; any other model id goes to OpenRouter."""
    if settings.embedding_model.startswith("intfloat/"):
        return E5Embeddings(settings.embedding_model)
    return OpenRouterEmbeddings(settings.embedding_model, settings.openrouter_api_key.get_secret_value())
