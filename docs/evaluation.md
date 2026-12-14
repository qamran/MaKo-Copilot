# RAG evaluation with RAGAs

How good are the MaKo Copilot's answers, measured rather than spot-checked? This page describes:
- what we measure and how;
- the results and what they mean;
- the limits of the numbers;
- how to reproduce them.

## Results

Seven runs on the same 15 golden questions, with the answer model `openai/gpt-6-luna`, the app's default retrieval settings and the judge `anthropic/claude-sonnet-5.5`:
- **Baseline** (run `20261014-131809`): the agent prompt as built in Phases 3–5.
- **After the prompt rules** (run `20261014-134745`): three answer-discipline rules added to the agent prompt because of the baseline's findings (see below; issue #47).
- **After row-level chunks** (run `20261015-102346`): process tables chunked one row per chunk (chunker v6, issue #48), to fix the retrieval miss the first two runs left (see [Row-level chunks](#row-level-chunks-for-process-tables)).
- **After reranking** (run `20261015-125230`): Jev reranks a wider candidate pool, and at most two pieces of one process step are kept (issue #49; see [Reranking](#reranking-and-split-words)).
- **After the split-word fix** (run `20261015-144218`): words that the PDF split at a table-cell line break are joined again (chunker v7, issue #50).
- **After the candidate-pool fix** (run `20261016-074049`): each retrieval list's top three hits always reach Jev (issue #51; see [Candidate pool](#candidate-pool-each-lists-top-hits)).
- **After the switch to Qwen embeddings** (run `20261016-091922`): `qwen/qwen3-embedding-8b` via OpenRouter instead of local e5 (6.7, issues #52–#54; see [Qwen embeddings](#qwen-embeddings-via-openrouter)).

Full tables: [baseline](../eval/results/20261014-131809.md) · [after the rules](../eval/results/20261014-134745.md) · [after row-level chunks](../eval/results/20261015-102346.md) · [after reranking](../eval/results/20261015-125230.md) · [after the split-word fix](../eval/results/20261015-144218.md) · [after the candidate-pool fix](../eval/results/20261016-074049.md) · [after the switch to Qwen](../eval/results/20261016-091922.md), each with a `.json` next to it.

| Metric | Baseline | After the prompt rules | After row-level chunks | After reranking | After the split-word fix | After the candidate-pool fix | After the switch to Qwen |
|---|---|---|---|---|---|---|---|
| **Faithfulness** | 0.90 | 0.98 | **1.00** | 0.90 | 0.92 | 0.94 | 0.93 |
| **Answer relevancy** | 0.93 | 0.93 | **0.94** | **0.94** | **0.94** | 0.93 | 0.86 (0.93 in an uncommitted e5 re-score) |
| **Context precision** | 0.68 | 0.71 | 0.65 | 0.81 | 0.83 | 0.89 | **0.91** |
| **Context recall** | 0.97 | 0.97 | **1.00** | 0.93 | 0.93 | **1.00** | **1.00** |
| Answers fully supported (faithfulness 1.00) | 11 of 15 | 14 of 15 | **15 of 15** | 12 of 15 | 13 of 15 | 12 of 15 | 12 of 15 |

By language: after the prompt rules, faithfulness 0.97 German / 1.00 English and context precision 0.62 German / 0.95 English; after row-level chunks, faithfulness 1.00 / 1.00 and context precision 0.65 / 0.62; after the split-word fix, faithfulness 0.98 / 0.75 and context precision 0.95 / 0.51; after the candidate-pool fix, faithfulness 0.92 / 1.00 and context precision 0.87 / 0.94; after the switch to Qwen, faithfulness 0.95 / 0.88 and context precision 0.89 / 0.98.

**Cost.**
- Collecting the answers costs about $0.02 per run.
- The judge spent $1.56 on the baseline, $0.85 on the second run, $1.15 on the third, $0.83 on the fourth, $0.90 on the fifth, $0.80 on the sixth and $0.81 on the seventh; later runs reuse cached judgements for the parts that haven't changed.
- A **cold run with an empty cache costs about $1.55–2.00** for about 190–200 judge calls. Most of them come from context precision, which makes one call per retrieved passage.
- The result files show the spend and this estimate.

### What the numbers say

- **Retrieval finds the facts (recall 0.97, then 1.00 with row-level chunks, 0.93 after reranking).** After the chunking fix, the passages contained everything the reference answer needs for all 15 questions; after reranking, for 14. Multi-query rewriting, metadata filters, hybrid search and Jev grading together do their job.
- **The answers stick to the passages (faithfulness 0.98 after the rules, 1.00 after row-level chunks, 0.90 after reranking and 0.92 after the split-word fix, both lowered by the one miss) and address the question (answer relevancy 0.93–0.94).**
- **Ranking got much better with reranking (context precision 0.65 → 0.81, then 0.83 after the split-word fix).** In the last run, ten of the eleven German questions score 1.00. Before reranking, the useful passage was usually among the six, but often not first, because neighbouring steps of the same process table ranked above it. This happened with a single search too (`wim-nb-antwort` 0.20). Three or four German questions per run also led the agent to search two or three times, which adds more passages. The four English questions each needed one search and scored 0.95, but four questions are too few to call that a language effect.
- **One English question lost its passage (recall 1.00 → 0.93).** `wim-geraeteuebernahme-angebot` scored 0 on faithfulness, precision and recall in both runs after reranking; see [Reranking](#reranking-and-split-words).

### What the baseline found

| Question | Baseline score | What happened |
|---|---|---|
| `gpke-lfa-schweigen` | recall 0.50, faithfulness 0.60 | **A wrong answer.** The rule ("if the old supplier doesn't answer by 09:00, this counts as confirmation") is in the knowledge base, but in one chunk (GPKE Teil 2, p. 22) that none of the agent's searches returned. The model then claimed the opposite, that silence is *not* consent, instead of saying the passages don't cover it. Two failures in a row: a retrieval miss on a single row of a large process table (known from the Phase 3 review), and the answer model not following its "say so plainly" rule. |
| `wim-kuendigung-antwort` (EN) | faithfulness 0.50 | The deadline is right, but the model added "without undue delay", which the passage doesn't say for this step, and wrote "received" where the rule counts from the day of transmission. |
| `wim-mitteilung-gesamtvorgang` | faithfulness 0.67 | An added "unverzüglich", plus a meta sentence ("for a calendar date I need the confirmed start"), which the judge counts as a claim. |
| `wim-geraeteuebernahme-angebot` (EN) | faithfulness 0.75 | It expanded ÜT wrongly ("Übertragungszeitpunkt" instead of Übermittlungstag), added "unverzüglich", and answered an English question in German. |

So the metrics caught real, if mostly small, inaccuracies. The habit of adding "unverzüglich" comes from GPKE wording, where many steps do say it, and the model generalises it.

### What we changed, and what moved

Three rules were added to the agent prompt (`src/agent.py`, test `test_prompt_has_the_answer_discipline_rules_from_the_ragas_run`):
1. State deadlines with the passage's wording for that step: no added qualifiers such as "unverzüglich", and ÜT means Übermittlungstag.
2. Never state the opposite of a passage. If no passage states the rule, say the passages don't cover it, even when a neighbouring rule seems to imply an answer.
3. Answer in the question's language even when the passages are German.

Results:
- **Faithfulness 0.90 → 0.98; fully supported answers 11 → 14 of 15.**
- **The English answers are now all faithful** (0.81 → 1.00). The device-takeover question is now answered in English with the right expansion of ÜT, and the termination answer counts from the day of transmission.
- **`gpke-lfa-schweigen` no longer contradicts the source.** The answer now describes what the passages do say: the grid operator ends the old supplier's assignment, by 12:00. It no longer claims that silence is not consent. **But the retrieval miss remains** (recall 0.50): the passage with the rule still isn't found, so the answer is incomplete rather than wrong. That needs a retrieval fix, not a prompt fix.
- **`wim-mitteilung-gesamtvorgang` did not move** (0.67). The model still adds "unverzüglich" and the meta sentence there, so rule 1 is not followed every time.
- Answer relevancy and recall did not change, as expected: the rules don't touch retrieval or topic. The small precision change (0.68 → 0.71) is noise from different search queries, not an effect of the rules.
- **A caveat on the comparison:** answers come from a model with some randomness, so a second run of the same prompt would also vary. With 15 questions, the clear signals are the ones tied to specific failures that disappeared: the contradicted source, the wrong language, the wrong ÜT. The faithfulness average on its own is weaker evidence.

### Row-level chunks for process tables

**The cause of the miss.** The GPKE, WiM and MaBiS process tables have the columns `Nr. | Aktion | Frist | Hinweis/Bemerkung`. `pymupdf4llm` breaks one process step into many lines with an empty `Nr.` cell and repeats the table header at every page break. Step Nr. 4 of the GPKE supplier switch ("Antwort auf Anfrage zur Beendigung der Zuordnung", deadline 09:00) runs over pages 20–22. The sentence "Verstreicht die Frist … gilt dies als Bestätigung" landed in a chunk without its step, action and deadline, next to step Nr. 5. No query about "the old supplier's silence" could match it.

**The fix (`src/rag/chunking.py`, chunker v6, issue #48).**
- Process tables are recognised by their header (`Nr.`, `Aktion`, `Frist`, also with empty header cells). AHB and MIG tables are untouched.
- Each step is reassembled cell by cell across continuation lines, repeated headers and page breaks.
- Each step becomes its own chunk, headed by `Nr. N · Aktion · Frist: …`. A long step is split, and every piece repeats that line. A deadline too long for the line (GPKE Nr. 1 puts the EEG rule first and the regular deadline after it) opens the body instead, in full.
- 6,303 chunks instead of 5,884, 700 of them process steps.

**A bug the live tests caught on the way.** The first version (v5) cut the step line at 300 characters, and with it the rest of the deadline cell. GPKE Nr. 1 lost its regular deadline ("Tag vor dem letzten WT vor dem Zuordnungsbeginn"), and so did 27 other steps in GPKE Teil 2. The live test for the Lieferbeginn question failed in 3 of 5 runs: the agent searched five times, found only the EEG half and ran out of steps. v6 keeps every deadline in full (test `test_long_deadline_cell_is_kept_in_full`); the same live test then passed 4 of 4, and all 51 live tests passed.

**What moved.**
- **`gpke-lfa-schweigen` is fixed: context recall 0.50 → 1.00.** The rule chunk now carries "Nr. 4 · Antwort auf Anfrage … · Frist: … 09:00 Uhr", and Jev grades it 2.98 of 3, the top passage. The answer states the rule.
- **Recall is 1.00 on all 15 questions, and all 15 answers are fully supported** (faithfulness 1.00; `wim-mitteilung-gesamtvorgang` 0.67 → 1.00).
- **Context precision fell 0.71 → 0.65, and it moved both ways.** It rose on six questions (`wim-antwort-abmeldung` 0.14 → 0.82, `wim-nb-antwort` 0.20 → 0.63, `gpke-zuordnung-lfn` 0.16 → 0.50) and fell on seven (`gpke-anmeldung-frist` 0.52 → 0.12, `wim-kuendigung-antwort` 1.00 → 0.25). The right passage is always there now, but often not first: every neighbouring step of the same table now looks alike ("Nr. · Aktion · Frist"), so steps 3, 5, 7 and 10 rank above step 1 for a question about step 1. The miss turned into a ranking problem.

### Reranking and split words

**Reranking (`src/rag/retriever.py`, issue #49).** The row-level run showed that Jev already knew the right order but was only used as a filter: it graded the `gpke-lfa-schweigen` rule chunk 2.98 of 3, the highest, yet the chunk was listed 5th.
- Jev now grades the top 15 fused candidates instead of six, and the best six are kept **sorted by grade** (equal grades keep the fusion order). With grading, each list is fetched 30 deep instead of 12.
- At most **two pieces of one process step** stay in the result (step = file + section + the `Nr. N · …` head line). GPKE Nr. 1 alone has 11 pieces, and they used to fill five of six slots.
- Without grading (toggle off or Jev error), the order is the fusion order as before, fetched at the old depth of 12, and the cap still applies.
- The RAG-steps view shows how many candidates Jev graded, how many pieces the cap removed, and the fusion rank of every kept passage, so the reordering is visible.

**What moved.** Context precision 0.65 → 0.81 after reranking, then 0.83 after the split-word fix. Per question (row-level run → reranking run → split-word run):
- `gpke-lfa-schweigen` 0.61 → 0.83 → 1.00: the rule chunk is now first.
- `gpke-zuordnung-lfn` 0.50 → 0.64 → 1.00 and `gpke-lieferende-bestaetigung` 0.64 → 0.85 → 1.00.
- `gpke-anmeldung-frist` 0.12 → 0.50 → 0.50: the chunk with the regular deadline is now first in the retrieval check.
- Faithfulness on the German questions: 1.00 → 0.96 → 0.98.

`wim-kuendigung-antwort` went 0.25 → 1.00 → 0.50 across the last three runs, and `aperak-fehlercodes` 1.00 → 0.48 → 0.52. With four English questions, the English average swings with every run.

**The miss.** `wim-geraeteuebernahme-angebot` (EN) scored 0 on faithfulness, precision and recall in both runs after reranking. Its answer gave a wrong deadline: "4th working day *before* the provisionally confirmed end of assignment", which is the rule of a different step (`wim-teil1.pdf:00110`, "Nr. 2 · ref Geräteübernahme"). The right rule is "4th working day *after* the request" (`00143`, "Nr. 2 · Geräteübernahmeangebot").
1. **Split words.** The step's text read "Geräteübernahme- angebot": `pymupdf4llm` writes a word broken inside a table cell as `Geräteübernahme-<br>angebot`, and the `<br>` became a space. About 2,600 words in the knowledge base were split like this ("Verpflicht- ungsanfrage" 183 times). Chunker v7 joins them (issue #50; compounds such as "UTILMD-Nachrichtenbeschreibung" keep their hyphen, and "Ein- und Ausspeisung" stays). BM25 now ranks `00143` 3rd for the question instead of not at all.
2. **Recall did not come back.** With a fixed set of queries, `00143` is in the result every time: in 4 of 4 searches, 1st for an agent-style query (Jev grade 2.94) and 3rd for the full English question (2.56). The deeper fetch does not push it out; it is 3rd–4th by fusion at both depths. But the vector search ranks it only 30th–35th for long questions. When the rewriter adds broad queries ("Welche Fristen und Prozessregeln gelten für die Geräteübernahme …?"), chunks that every query finds win the fusion, and `00143` falls out of the 15 candidates. These runs do not store the agent's own `search_kb` query, so this last step is inferred from the retrieval checks.
3. **What the wider pool costs.** When the right chunk is missing, the wider pool brings in a sibling with a similar rule, and Jev grades it almost as high (2.8). Before reranking, this question was answered correctly in both earlier runs. A reranker trades this risk for precision.

The goal of the work, precision above 0.71 with recall 1.00, is half met: **precision 0.83 is met, recall 0.93 is not**, because of this one question.

### Candidate pool: each list's top hits

**The fix (`src/rag/retriever.py`, issue #51).** Jev now grades the top 15 by fusion **plus every passage in the top three of any single list** (vector or BM25, per query), up to 32 passages. A passage that only BM25 finds, like `00143`, can no longer be outvoted by passages that every broad rewritten query finds. The eval samples now also store each search's queries, so a future miss can be traced.

**What moved** (split-word run → candidate-pool run):
- **Recall 0.93 → 1.00, precision 0.83 → 0.89, faithfulness 0.92 → 0.94.** All four goals of #49 are now met.
- **`wim-geraeteuebernahme-angebot` 0 → 1.00** on faithfulness, precision and recall. The retrieval check shows `00143` in the pool (12th of 21 candidates) and 3rd in the result, and the answer gives the right deadline (4th working day *after* the request).
- `wim-kuendigung-antwort` precision 0.50 → 1.00 and `aperak-fehlercodes` 0.52 → 0.75. English precision is 0.94.
- Some German answers moved the other way: precision `gpke-zuordnung-lfn` 1.00 → 0.58 and `wim-korridor` 1.00 → 0.69. Faithfulness `wim-nb-antwort` 1.00 → 0.67, `gpke-anmeldung-frist` 1.00 → 0.75 and `gpke-zuordnung-lfn` 1.00 → 0.75 (12 of 15 fully supported). The run-to-run swings of earlier runs were of the same size, so with 15 questions this is variance, not a measured regression.

### Qwen embeddings via OpenRouter

**The switch (6.7, issues #52–#54).** Embeddings moved from local `intfloat/multilingual-e5-base` to `qwen/qwen3-embedding-8b` via OpenRouter, pinned to the zero-data-retention providers Nebius and DeepInfra. Reasons and alternatives: [embedding-model decision](embedding-model-decision.md). The comparison is against run six, the same code on e5.

**What moved:**
- **Recall 1.00 → 1.00, precision 0.89 → 0.91, faithfulness 0.94 → 0.93.** All success criteria met (recall 1.00, precision ≥ 0.89, faithfulness ≥ 0.92).
- **Answer relevancy 0.93 → 0.86 is a scale change, not worse answers.** Re-scoring the same answers of run seven with e5 embeddings gave 0.93, exactly the e5 baseline. That re-score is not committed: the scorer writes to the run's own result file, so it was run on a copy and the Qwen-scored file was kept. Judgements were cached, so it cost nothing.
- **The noise floor finally works.** With Qwen, the top-1 cosine of the 15 golden questions is 0.64–0.83, and of 6 off-topic questions 0.31–0.49. With e5 the two overlapped ("Wie backe ich Brot?" scored 0.80). The floor is now 0.50 (dev-plan › Retrieval thresholds); Jev stays the relevance filter.
- Per question, precision moved both ways: `wim-korridor` 0.69 → 1.00 and `aperak-fehlercodes` 0.75 → 0.90, but `gpke-zuordnung-lfn` 0.58 → 0.17. Faithfulness rose on three answers and fell on three (`wim-kuendigung-antwort` 1.00 → 0.50), 12 of 15 fully supported in both runs. Swings of this size appeared between earlier runs too.

**What it cost:**
- **Slower answers:** collecting the 15 answers took 453 s instead of 168 s (about 30 s instead of 11 s per question, `collect_seconds` in the result files), because every query is now an API call. The retrieval check's logs (not committed) showed about 8–9 s per search instead of about 4 s, with one slow first search of 25 s; the live tests took 6 min instead of 3.6. Part of the gap may be OpenRouter's slowness that day.
- **The ingest did not get faster:** 67 min with Qwen against about an hour with e5. PDF extraction and chunking, not embedding, take most of the time, and the ingest's Python worker still held about 950 MB. Searches, the app and the evaluation no longer load e5.
- **Money:** about $0.03 for the re-embed; per search negligible.

### Does the judge discriminate?

A judge is only useful if its scores separate good answers from bad ones (Sprint 1 review). The spread below comes from the 7 committed runs × 15 questions; `uv run python -m eval.judge_spread` reproduces it from `eval/results/*.json` without new judge calls.

| Metric | Scores | Min | Max | Std. dev. | At 1.00 | Below 0.5 |
|---|---|---|---|---|---|---|
| Faithfulness | 105 | 0.00 | 1.00 | 0.17 | 89 | 2 |
| Answer relevancy | 105 | 0.70 | 1.00 | 0.05 | 2 | 0 |
| Context precision | 105 | 0.00 | 1.00 | 0.29 | 57 | 25 |
| Context recall | 105 | 0.00 | 1.00 | 0.15 | 101 | 2 |

**What separates:**
- **Context precision** spreads the most (std. dev. 0.29, 25 scores below 0.5). It tracked every ranking change: 0.65 with sibling steps ranked above the right one, 0.81–0.91 after reranking.
- **Faithfulness and context recall** sit at 1.00 most of the time, so they are not graded scales. Where we checked, their lowest scores fall on real failures:
  - the confidently wrong deadline for `wim-geraeteuebernahme-angebot` (runs 4 and 5) scored **0.00 / 0.00**;
  - the baseline answer that contradicted its source (`gpke-lfa-schweigen`) scored 0.60 / 0.50;
  - the baseline answers with an added "unverzüglich", a wrong ÜT expansion or the wrong language scored 0.50–0.75.

  The four baseline cases were checked by hand (see [What the baseline found](#what-the-baseline-found)); the later faithfulness scores between 0.50 and 0.80 (runs 4–7) were not inspected one by one, so whether each of them marks a real error is not verified.

**What does not separate:**
- **Answer relevancy** never fell below 0.70 (std. dev. 0.05). It rated the wrong-deadline answer 0.88 and 0.94: the answer was on topic, just wrong.
- Its scale also depends on the embedding model (0.86 with Qwen, 0.93 with e5 for the same answers).

So answer relevancy is reported, but no decision in this project rests on it. Decisions rest on faithfulness and recall (is it right and supported?) and on precision (is it ranked first?).

**Constraint vs decision:**
- **The constraint:** the course key's allow-list decides which models can be called at all.
- **The engineering decision** is everything else:
  - a judge from **another model family** than the answer model (`claude-sonnet-5.5` judging `gpt-6-luna`), against self-preference;
  - **claim-by-claim metrics** instead of a 1–5 score: faithfulness splits the answer into statements and checks each one, so a single wrong deadline costs the whole answer instead of disappearing in a "4/5";
  - a **probe** with RAGAs' exact request shape before the first run.
- Jev's relevance grading, the other model that scores in this project, uses an **anchored rubric**: four levels, each described ("unrelated", "same topic but does not help", "contains part of the answer", "answers the question directly"). Its thresholds were calibrated on measured grades (Decisions › Retrieval thresholds).

### What we would change next

1. **Measure variance:** run each configuration two or three times and compare averages, so single-question swings stop looking like effects.
2. **Fewer, better searches:** pass the first search's passages to the next query as negative examples, or cap the agent at two searches per question.
3. **A larger and harder set:** 15 questions are enough to find failure modes, not to compare small changes. Add multi-hop questions, "not covered" questions (where the right answer is to decline), questions per message type, and repeated runs to measure answer variance.

## What is measured

We use [RAGAs](https://github.com/vibrantlabsai/ragas) 0.4.3. A judge model reads each question, the copilot's answer, the passages the copilot retrieved and a reference answer, and scores four aspects from 0 to 1:

| Metric | Question it answers | Low score means | Judge input |
|---|---|---|---|
| **Faithfulness** | Is every claim in the answer supported by the retrieved passages? | the answer says things the passages don't (hallucination, or knowledge from outside the KB) | answer, passages |
| **Answer relevancy** | Does the answer address the question that was asked? | the answer drifts, hedges or answers another question | question, answer (+ embeddings) |
| **Context precision** | Are the passages that help ranked at the top? | retrieval returns relevant passages, but buries them under noise | question, passages, reference |
| **Context recall** | Do the passages contain everything the reference answer needs? | retrieval missed the passage with the fact | passages, reference |

The first two judge the **generation** (the answer model and its prompt). The last two judge the **retrieval** (multi-query, filters, hybrid search, Jev grading).

How the scores are computed, in short:
- **Faithfulness** splits the answer into statements and checks each against the passages: supported statements / all statements.
- **Answer relevancy** generates three questions from the answer and takes their mean cosine similarity to the real question.
- **Context precision** checks each passage for usefulness against the reference and takes the average precision over the ranking.
- **Context recall** checks each statement of the reference against the passages.

## The question set

[`eval/golden.yaml`](../eval/golden.yaml) holds **15 questions: 11 German and 4 English**. They cover the processes clerks ask about most:
- WiM metering-operator change: registration lead time, the grid operator's answer, the realisation window, deregistration, device takeover;
- GPKE supplier switch: registration deadline, reply times, the old supplier's silence;
- the MaKo working-day definition;
- where APERAK error codes are defined.

Every reference answer:
- states a fact that was **verified against the source PDF page** during research. Each item links its research note (`verified_in`) and names the passage (`source`);
- is written **in our own words**. No EDI@Energy text is copied; `tests/test_golden.py` checks that references are short paraphrases;
- is answerable **from the knowledge base alone**. These questions test RAG, not the deterministic tools, which have their own unit tests.

## The judge

**`anthropic/claude-sonnet-5.5`** via OpenRouter (dev-plan › Decisions › RAGAs judge):
- **Another model family** than the answer model (`openai/gpt-6-luna`). LLM judges tend to score answers from their own family higher.
- **Strong at claim-by-claim checking** of dense German regulatory text, which faithfulness and context precision depend on.
- **Verified with the course key.** A live probe confirmed that it accepts RAGAs' exact request shape: `response_format=json_object` with `temperature=0.01` and `top_p=0.1`.

RAGAs' prompts are English instructions with English examples. We translate the examples to German once per judge (`prompt.adapt("german", …)`), so the statements and generated questions stay in German. The result is cached.

**Answer relevancy embeddings** use the app's own embedding model: local `intfloat/multilingual-e5-base` up to run six, `qwen/qwen3-embedding-8b` via OpenRouter from run seven (6.7). Both sides of the comparison are questions, so both are embedded as queries (e5's `query:` prefix, Qwen's query instruction). **The two scales differ:** the same answers of run seven score 0.86 with Qwen and 0.93 with e5, because e5's cosine scores are compressed towards 1. Compare answer relevancy only between runs scored with the same embedding model.

## How it runs

Two steps in two Python environments:

```text
eval/golden.yaml ──► eval/collect.py ──► eval/runs/<run-id>/samples.json ──► eval/score.py ──► eval/results/<run-id>.json/.md
                     app environment       (gitignored: holds licensed        isolated eval        (committed: scores only)
                     real agent, real KB    passages and answers)              environment
```

1. **Collect** (`uv run python -m eval.collect`) runs the **real agent** on every question. Each question is a fresh turn with the app's defaults: multi-query, metadata filters, hybrid search and Jev grading on, k = 6. It records the answer, the passages every `search_kb` call returned (in citation order) and which tools ran.
2. **Score** (`uv run --project eval python -m eval.score --run eval/runs/<run-id>`) runs the four metrics in an isolated uv project ([`eval/pyproject.toml`](../eval/pyproject.toml)).

Why two environments: adding `ragas` to the app's lockfile would downgrade `openai` from 3.29 to 3.3 for the app itself, through `instructor`'s pins. The isolated project keeps the app's dependencies unchanged and has its own lock. `ragas` 0.4.3 also needs `langchain-community<0.4.2`, because 0.4.2 removed a module that `import ragas` loads. See the [research note](research/2026-10-14-1439-ragas-api.md) for the details.

**Rules the scorer enforces:**
- **No licensed text in git.** The samples stay in gitignored `eval/runs/`. Before writing, the scorer checks that no 40-character run of any passage or answer appears in the result files.
- **Exclusions instead of fake zeros:**
  - A sample without passages (the agent did not search) gets no faithfulness or context scores.
  - An answer saying the passages don't cover the question gets no answer-relevancy score: RAGAs scores such answers 0 by design.
  - A metric that fails (timeout, unparsable judge output) is recorded as missing with its error type.
- **Telemetry off** (`RAGAS_DO_NOT_TRACK=true`). The judge's answers are cached per judge model in gitignored `data/eval_cache/`, so a re-run with the same judge costs nothing.

## Reproduce

```bash
uv run python -m eval.collect                                   # ~2 min, about $0.02 (answer, helper and Jev models)
uv sync --project eval                                          # once: the isolated scorer environment
uv run --project eval python -m eval.score --run eval/runs/<run-id>        # prints the report; cold run ≈ $2, re-runs hit the cache
uv run --project eval python -m eval.score --run eval/runs/<run-id> --limit 2   # smoke test on 2 questions
```

The knowledge base must be built first (`uv run python -m src.rag.ingest`), and `OPENROUTER_API_KEY` set in `.env`.

## Limitations

- **15 questions, one run per prompt version, one judge.** The scores show failure modes and orders of magnitude, not small differences. An LLM judge is itself fallible; a second judge model would show how stable the scores are.
- **Answer relevancy is compressed.** It uses e5 cosine similarity, which sits in a narrow high band for any on-topic text (dev-plan › Retrieval thresholds). Use it to compare runs of this setup, not against published RAGAs numbers, which use OpenAI embeddings.
- **The disclaimer is removed before judging.** Every answer ends with "operational help, not legal advice; the cited PDF is binding". The judge would count it as claims the passages don't support (a correct answer scored 0.33 in the smoke run), so faithfulness and answer relevancy judge the answer without that sentence (`eval/report.py` `strip_disclaimer`, tested on all 15 answers).
- **Tool results are not contexts.** Three answers per run also called `calc_deadline`. Its output isn't a passage, so a statement taken from it can count as unsupported. These rows are flagged "also used calc_deadline" in the result table. The deterministic tools are covered by their own unit tests and live tests.
- **German prompt adaptation** translates RAGAs' few-shot examples, not its instructions. Its effect on the scores was not measured separately.
- **Passages repeated across searches count once.** When the agent searches several times, the passages of all searches form one list in citation order, so context precision partly judges the order of the searches, not only the ranking within one.
- **Licensed sources:** the questions and references are our own paraphrases of verified facts. The committed results hold scores only.
