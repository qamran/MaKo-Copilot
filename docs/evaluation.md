# RAG evaluation with RAGAs

How good are the MaKo Copilot's answers, measured rather than spot-checked? This page describes:
- what we measure and how;
- the results and what they mean;
- the limits of the numbers;
- how to reproduce them.

## Results

Two runs on the same 15 golden questions, with the answer model `openai/gpt-6-luna`, the app's default retrieval settings and the judge `anthropic/claude-sonnet-5.5`:
- **Baseline** (run `20261014-131809`): the agent prompt as built in Phases 3–5.
- **After the prompt rules** (run `20261014-134745`): three answer-discipline rules added to the agent prompt because of the baseline's findings (see below; issue #47).

Full tables: [baseline](../eval/results/20261014-131809.md) · [after](../eval/results/20261014-134745.md), each with a `.json` next to it.

| Metric | Baseline | After the prompt rules | Change |
|---|---|---|---|
| **Faithfulness** | 0.90 | **0.98** | +0.08 |
| **Answer relevancy** | 0.93 | **0.93** | ±0 |
| **Context precision** | 0.68 | **0.71** | +0.03 |
| **Context recall** | 0.97 | **0.97** | ±0 |
| Answers fully supported (faithfulness 1.00) | 11 of 15 | **14 of 15** | +3 |

By language (after): faithfulness 0.97 German / 1.00 English; context precision 0.62 German / 0.95 English.

**Cost.**
- Collecting the answers costs about $0.02 per run.
- The judge spent $1.56 on the baseline and $0.85 on the second run; the second run reused cached judgements for the parts that hadn't changed.
- A **cold run with an empty cache costs about $1.90–2.00** for about 200 judge calls. Most of them come from context precision, which makes one call per retrieved passage.
- The result files show the spend and this estimate.

### What the numbers say

- **Retrieval finds the facts (recall 0.97).** For 14 of 15 questions, the passages contained everything the reference answer needs. Multi-query rewriting, metadata filters, hybrid search and Jev grading together do their job.
- **The answers stick to the passages (faithfulness 0.98 after the rules) and address the question (answer relevancy 0.93).**
- **Retrieval ranking is noisy (context precision 0.71; German 0.62).** The useful passage is usually among the six, but often not first, because neighbouring steps of the same process table rank above it. This happens with a single search too (`wim-nb-antwort` 0.20). Three or four German questions per run also led the agent to search two or three times, which adds more passages. The four English questions each needed one search and scored 0.95, but four questions are too few to call that a language effect.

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

### What we would change next

1. **Retrieval of single table rows:** a reranker over the fused passages, or row-level chunks for process tables, so a rule like "silence counts as confirmation" is its own passage. Success means context recall 1.00 on `gpke-lfa-schweigen` and higher context precision overall.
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

**Answer relevancy embeddings** use the app's own local `intfloat/multilingual-e5-base`. Both sides of the comparison are questions, so both get e5's `query:` prefix.

## How it runs

Two steps in two Python environments:

```text
eval/golden.yaml ──► eval/collect.py ──► eval/runs/<run-id>/samples.json ──► eval/score.py ──► eval/results/<run-id>.json/.md
                     app environment       (gitignored: holds licensed        isolated eval        (committed: scores only)
                     real agent, real KB    passages and answers)              environment
```

1. **Collect** (`uv run python -m eval.collect`) runs the **real agent** on every question. Each question is a fresh turn with the app's defaults: multi-query, metadata filters, hybrid search and Jev grading on, k = 6. It records the answer, the passages every `search_kb` call returned (in citation order) and which tools ran.
2. **Score** (`uv run --project eval python -m eval.score --run eval/runs/<run-id>`) runs the four metrics in an isolated uv project ([`eval/pyproject.toml`](../eval/pyproject.toml)).

Why two environments: adding `ragas` to the app's lockfile would downgrade `openai` from 3.29 to 3.3 for the app itself, through `instructor`'s pins. The isolated project keeps the app's dependencies unchanged and has its own lock. `ragas` 0.4.3 also needs `langchain-community<0.4.2`, because 0.4.2 removed a module that `import ragas` loads. See the [research note](research/2026-10-14-ragas-api.md) for the details.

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
