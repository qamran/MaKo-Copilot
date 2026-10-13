"""Query translation: the helper model rewrites a question into search queries for the German knowledge base."""

from collections.abc import Callable

from pydantic import BaseModel, Field

REWRITE_PROMPT = """You rewrite questions about German energy market communication (MaKo) into search queries for a German knowledge base: BNetzA determinations (GPKE, WiM, MaBiS), EDI@Energy guides (UTILMD, MSCONS, APERAK, Prüfidentifikatoren) and the MsbG.

Return exactly 3 German search queries:
1. The question with abbreviations expanded, e.g. LFW → Lieferantenwechsel, NB → Netzbetreiber, MaLo → Marktlokation, MSB → Messstellenbetreiber.
2. The question in the formal terms of the determinations and message guides.
3. A step-back query that names the general process or rule behind the question.

Keep codes exactly as written, e.g. Z29, E_0003, 55001."""


class QueryVariants(BaseModel):
    queries: list[str] = Field(description="Search queries, one per string")


def make_rewriter(model) -> Callable[[str], list[str]]:
    structured = model.with_structured_output(QueryVariants, method="json_schema")

    def rewrite(question: str) -> list[str]:
        result = structured.invoke([("system", REWRITE_PROMPT), ("user", question)])
        return [q.strip() for q in result.queries if q.strip()][:3]

    return rewrite
