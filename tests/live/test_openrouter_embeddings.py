import math

import pytest

from src.config import get_settings
from src.rag.embeddings import OpenRouterEmbeddings

pytestmark = pytest.mark.live


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def test_qwen_via_openrouter_ranks_related_passage_higher():
    """Synthetic sentences only: no knowledge-base text leaves the laptop in a test. The provider check inside
    OpenRouterEmbeddings raises if a host outside the zero-retention pin answers."""
    s = get_settings()
    emb = OpenRouterEmbeddings("qwen/qwen3-embedding-8b", s.openrouter_api_key.get_secret_value())
    query = emb.embed_query("Bis wann muss die Anmeldung beim Netzbetreiber eingehen?")
    related, unrelated = emb.embed_documents(
        [
            "Die Anmeldung zum Lieferbeginn muss spätestens am Tag vor dem letzten Werktag beim Netzbetreiber eingehen.",
            "Der Zähler wird jährlich vom Messstellenbetreiber geeicht und versiegelt.",
        ]
    )
    assert len(query) == len(related) == 4096
    assert cosine(query, related) > cosine(query, unrelated)
