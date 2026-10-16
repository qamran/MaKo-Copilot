"""Retrieval check without the answer model: `uv run python -m eval.check_retrieval ["question" …]`.

Builds the store, BM25, rewriter and grader exactly as eval/collect.py does and prints, per question, the graded pool
in RRF order and the result in final order (chunk_id, page, RRF rank, grade).
"""

import sys
import time

QUESTIONS = [
    "Was gilt, wenn der bisherige Lieferant bis 09:00 Uhr nicht auf die Anfrage zur Beendigung seiner Zuordnung antwortet?",
    "Bis wann muss die Anmeldung zum Lieferbeginn beim Netzbetreiber eingehen?",
    "By when must the previous metering point operator send its device takeover offer (Geräteübernahmeangebot)?",
]


def main(questions: list[str]) -> None:
    from src import llm
    from src.config import get_settings
    from src.rag import grading, query_translation, store
    from src.rag.bm25 import BM25Index
    from src.rag.retriever import Filters, RetrievalOptions, search

    s = get_settings()
    options = RetrievalOptions(multi_query=True, use_filters=True, hybrid=True, grade=True, k=s.retrieval_k,
                               min_score=s.retrieval_min_score, min_grade=s.retrieval_min_grade)
    kb = store.open_store(s)
    bm25 = BM25Index.load(s.vectorstore_dir / "chunks.jsonl")
    rewrite = query_translation.make_rewriter(llm.get_chat_model("helper"))
    grade = grading.make_grader(llm.get_decision_model())
    for question in questions:
        started = time.perf_counter()
        result = search(question, kb, bm25, Filters(doc_type="festlegung"), options, rewrite=rewrite, grade=grade)
        took = time.perf_counter() - started
        st = result.steps
        print(f"\n## {question}\nqueries: {st.queries}\ncandidates {st.candidates} · below threshold {st.dropped_by_grade}"
              f" · capped {st.capped_by_step} · {took:.1f} s" + (f" · grading error: {st.grading_error}" if st.grading_error else ""))
        print("pool (RRF order):")
        for n, (chunk_id, g) in enumerate(st.grades.items(), start=1):  # built in candidate order = RRF order
            print(f"  {n:2d}. {chunk_id}  grade {g:.2f}")
        print("result:")
        for c, rank in zip(result.chunks, st.rrf_ranks):
            head = c.text.partition("\n\n")[2].split("\n", 1)[0][:70]
            grade_text = f"{c.grade:.2f}" if c.grade is not None else "-"
            print(f"  {c.metadata.get('chunk_id')}  p.{c.metadata.get('page')}  rrf#{rank}  grade {grade_text}  {head}")


if __name__ == "__main__":
    main(sys.argv[1:] or QUESTIONS)
