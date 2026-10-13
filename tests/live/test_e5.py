import math

import pytest

from src.rag.embeddings import E5Embeddings

pytestmark = pytest.mark.live


def cosine(a, b):
    return sum(x * y for x, y in zip(a, b))


def test_real_model_ranks_related_passage_higher():
    emb = E5Embeddings("intfloat/multilingual-e5-base")
    query = emb.embed_query("Bis wann muss die Anmeldung beim Netzbetreiber eingehen?")
    related, unrelated = emb.embed_documents(
        [
            "Die Anmeldung zum Lieferbeginn muss spätestens am Tag vor dem letzten Werktag beim Netzbetreiber eingehen.",
            "Der Zähler wird jährlich vom Messstellenbetreiber geeicht und versiegelt.",
        ]
    )
    assert math.isclose(sum(x * x for x in query), 1.0, rel_tol=1e-3)
    assert cosine(query, related) > cosine(query, unrelated)
