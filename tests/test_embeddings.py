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
