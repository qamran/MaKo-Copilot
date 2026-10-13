from src.rag.query_translation import REWRITE_PROMPT, QueryVariants, make_rewriter
from tests.fakes import FakeStructuredModel


def test_rewriter_returns_up_to_three_clean_queries():
    model = FakeStructuredModel(QueryVariants(queries=[" Anmeldung Lieferantenwechsel Netzbetreiber ", "", "Frist Anmeldung GPKE", "x", "y"]))
    queries = make_rewriter(model)("Bis wann Anmeldung LFW beim NB?")
    assert queries == ["Anmeldung Lieferantenwechsel Netzbetreiber", "Frist Anmeldung GPKE", "x"]


def test_rewriter_uses_json_schema_and_the_prompt():
    model = FakeStructuredModel(QueryVariants(queries=["a"]))
    make_rewriter(model)("Frage")
    schema, method, messages = model.calls[0]
    assert schema is QueryVariants and method == "json_schema"
    assert messages == [("system", REWRITE_PROMPT), ("user", "Frage")]


def test_prompt_asks_for_expansion_formal_terms_step_back_and_kept_codes():
    for phrase in ["abbreviations expanded", "formal terms", "step-back", "Z29"]:
        assert phrase in REWRITE_PROMPT
