"""multilingual-e5 embeddings. e5 expects 'query: ' and 'passage: ' prefixes."""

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
