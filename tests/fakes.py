import math
import re

from langchain_core.embeddings import Embeddings


class KeywordEmbeddings(Embeddings):
    """Deterministic, L2-normalised bag-of-words vectors over a small MaKo vocabulary.

    Texts sharing vocabulary are similar; texts without shared terms are nearly orthogonal.
    """

    VOCAB = [
        "malo", "melo", "lieferbeginn", "anmeldung", "frist", "werktag", "aperak", "utilmd",
        "mscons", "zähler", "msb", "wechsel", "marktlokation", "messlokation", "feiertag",
    ]

    def _vector(self, text: str) -> list[float]:
        words = re.findall(r"\w+", text.lower())
        v = [float(sum(1 for w in words if w.startswith(term))) for term in self.VOCAB] + [0.01]
        norm = math.sqrt(sum(x * x for x in v))
        return [x / norm for x in v]

    def embed_documents(self, texts):
        return [self._vector(t) for t in texts]

    def embed_query(self, text):
        return self._vector(text)
