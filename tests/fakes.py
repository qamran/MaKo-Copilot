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


from types import SimpleNamespace


class FakeStructuredModel:
    """Stands in for a chat model's with_structured_output(...)."""

    def __init__(self, result):
        self.result = result
        self.calls = []

    def with_structured_output(self, schema, method=None):
        fake = self

        class Runner:
            def invoke(self, messages):
                fake.calls.append((schema, method, messages))
                return fake.result

        return Runner()


class FakeClassifier:
    """Stands in for TypeSafeClassifier: answers Score questions with fixed values."""

    def __init__(self, scores: dict[str, float]):
        self.scores = scores
        self.requests = []

    def invoke(self, request):
        self.requests.append(request)
        return SimpleNamespace(scores={key: SimpleNamespace(score=value) for key, value in self.scores.items()})
