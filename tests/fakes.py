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
        return SimpleNamespace(
            model="typesafe/jev-1.13",
            usage=SimpleNamespace(input_tokens=50, output_tokens=1),
            scores={key: SimpleNamespace(score=value) for key, value in self.scores.items()},
        )


from langchain_core.language_models import BaseChatModel
from langchain_core.outputs import ChatGeneration, ChatResult


class ScriptedChatModel(BaseChatModel):
    """Returns pre-written AIMessages in order (tool calls included); records what it was sent."""

    responses: list
    seen: list = []

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.seen.append(list(messages))
        return ChatResult(generations=[ChatGeneration(message=self.responses.pop(0))])

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self) -> str:
        return "scripted"


class FakeGuardClassifier:
    """Stands in for TypeSafeClassifier on guard requests: fixed injection probability and topic distribution."""

    def __init__(self, injection: float = 0.02, topic: dict[str, float] | None = None, error: Exception | None = None):
        self.injection, self.error = injection, error
        self.topic = topic or {"mako": 0.95, "smalltalk": 0.03, "off_topic": 0.02}
        self.requests = []

    def invoke(self, request):
        self.requests.append(request)
        if self.error:
            raise self.error
        nouls = {"injection": SimpleNamespace(noul=self.injection)} if "injection" in request["questions"] else {}
        best = max(self.topic, key=self.topic.get)
        return SimpleNamespace(
            model="typesafe/jev-1.13", usage=SimpleNamespace(input_tokens=80, output_tokens=2), nouls=nouls,
            choices={"topic": SimpleNamespace(choice=best, probabilities=self.topic, confidence=0.9)},
        )
