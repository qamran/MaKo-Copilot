# Reflection: problems, edge cases and improvements

Each item reads **failure → why → what was done → what I'd change next**. The evidence is named as a file, a test or a [dev-plan](../dev-plan.md) decision.

## 1. Retrieval: similarity is not relevance

- **Failure:** a fixed cosine threshold let off-topic passages through. "Wie backe ich Brot?" scored 0.80 against the KB, higher than one real English MaKo question.
- **Why:** `multilingual-e5-base` compresses scores. Relevant passages scored 0.84–0.89 and off-topic ones 0.75–0.83, so no threshold separates them.
- **Done:** cosine is only a noise floor (0.75). Jev grades every retrieved passage against the question in one request, and passages below 0.9 on a 0–3 rubric are dropped (corrective RAG; `src/rag/grading.py`, Decisions › Retrieval thresholds).
- **Measured** ([evaluation](evaluation.md)): on 15 golden questions, context recall is 0.97–1.00, so grading does not cost recall, but context precision was only 0.65–0.71. The useful passage was retrieved, yet often not ranked first.
- **Done:** Jev now reranks: it grades the top 15 fused candidates and the best six are kept by grade, with at most two pieces of one process step (#49). Context precision 0.65 → 0.83.
- **The trade-off:** recall fell to 0.93. For one English question, the passage with the rule never reached the 15 candidates (vector rank 30–35, outvoted in the fusion by broad rewritten queries), and Jev promoted a neighbouring step with a similar-sounding rule. The answer gave a wrong deadline. Before, that question was answered correctly. A reranker can only choose among the candidates it is given, and a confident wrong neighbour is worse than a lower-ranked right passage.
- **Done:** each retrieval list's top three hits now always join the candidates (#51). Recall is back to 1.00, precision rose to 0.89, and the device-takeover answer is correct again.
- **Lesson:** a reranker can only fix the order of what it is given. Fusion by consensus favours passages that every query finds, so a passage that only one method finds needs its own way into the pool.

- **Later: the embedding model itself.** The local e5 model held about 1–2 GB in every job and, with a memory-tight laptop, got long jobs killed three times. It also compressed scores so much that no threshold worked. Moving to `qwen/qwen3-embedding-8b` via OpenRouter (6.7) needed a licence decision first: the licensed text now leaves the laptop, but only to zero-retention providers pinned in code, and the code refuses any other host.
- **Measured:** quality held (recall 1.00, precision 0.91, faithfulness 0.93), and Qwen separates on-topic from off-topic questions (0.64–0.83 against 0.31–0.49), so the noise floor works for the first time. The cost: answers take longer (about 30 s instead of 11 s per question in the RAGAs collection run), and the app needs the network (it falls back to BM25 when OpenRouter is down).
- **What I got wrong:** I expected the switch to cut the one-hour ingest. It didn't (67 min): PDF extraction and chunking dominate. I had written "most of it embedding" in the README without measuring it. Measure before you attribute.

## 2. Chunking: silent truncation

- **Failure:** 2,177 of 4,292 chunks were longer than e5's 512-token input and were cut off without an error.
- **Why:** the first chunker capped characters (1,400). Markdown tables from the AHB PDFs tokenise far denser than prose.
- **Done:** chunks are capped at 400 e5 tokens, measured with the model's own tokenizer. A fingerprint re-indexes a document when the chunker changes (`src/rag/chunking.py`, `ingest.py`).
- **Second failure:** a single row of a large GPKE process table could not be found. PDF extraction breaks one process step into many lines and repeats the table header at page breaks, so the rule "silence counts as confirmation" sat in a chunk without its step and deadline (RAGAs recall 0.50 on `gpke-lfa-schweigen`).
- **Done:** process tables are reassembled row by row; each step is one chunk headed by "Nr. · Aktion · Frist" (chunker v6, #48). Recall rose to 1.00 on all 15 questions. On the way, the live tests caught a bug of my own: the first version cut that head line at 300 characters and dropped the rest of 28 deadline cells. A cap that cuts text is the same mistake as the first one, so v6 never cuts a deadline cell (only an action name over 300 characters would be shortened; none is). HTML tags left by the PDF extraction are removed too (chunker v4, #46).
- **Third failure:** a word broken inside a table cell came out as "Geräteübernahme- angebot" (the PDF converter writes `-<br>`, and the cleanup turned `<br>` into a space). About 2,600 words were split like this, so neither BM25 nor e5 matched "Geräteübernahmeangebot".
- **Done:** chunker v7 joins them; real compounds keep their hyphen, and "Ein- und Ausspeisung" stays (#50). Neighbouring steps that looked alike after v6 are now ordered by the reranker (section 1).

## 3. A security exception became a bypass

- **Failure:** the independent Phase 5 review found that a message starting with `UNB+` skipped the whole input guard. The heuristics saw no text, the injection question was never asked, and the raw text reached the model.
- **Why:** EDIFACT pastes were exempted from the injection check, and "is EDIFACT" meant "contains `UNB+`". An exception in a security filter is attack surface.
- **Done:** a message counts as EDIFACT only with at least three real segments. The injection question is always asked, with the first 500 characters of the paste in Jev's input, and the heuristics run on the whole message (`src/security/validation.py` `edifact_part`, `injection.py`; tests `test_a_bare_unb_prefix_does_not_hide_an_injection`, `test_injection_inside_edifact_segments_is_flagged`).
- **Next:** treat every guard exception as a feature that needs its own adversarial test before it ships.

## 4. Classifier thresholds drift

- **Failure risk:** the follow-up "And in English please?" scored 0.37 on the off-topic question in calibration, and 0.51 in a later run, against a refusal threshold of 0.7.
- **Why:** Jev's probabilities move between runs and between model versions. `langchain-typesafe` is an alpha library.
- **Done:**
  - thresholds are calibrated on fixed lists (`tests/security_prompts.py`) with the margins recorded (Decisions › Guard thresholds);
  - the live suite fails if a normal question is refused;
  - the logs store the probabilities, so drift is visible.
- **Next:** a scheduled calibration job that re-runs the lists and alerts when the margin shrinks. A second opinion (a small LLM) only inside the ambiguous band.

## 5. Hallucination outside the knowledge base

- **Risk:** the model answers from its own knowledge when the passages don't cover a question.
- **Done:**
  - the system prompt requires `[n]` citations and an explicit "the passages don't answer this";
  - Jev grading removes unrelated passages, so the model is not handed misleading context;
  - deterministic facts (check digits, deadlines) come only from tools.
- **Measured** ([evaluation](evaluation.md)): baseline faithfulness was 0.90. The judge caught small additions ("unverzüglich" where the passage gives only the deadline), an English question answered in German, and one **wrong answer**. For `gpke-lfa-schweigen`, retrieval missed the single table row with the rule, and the model asserted the opposite instead of saying the passages don't cover it.
- **Done:** three answer-discipline rules in the agent prompt. Faithfulness rose to 0.98, and fully supported answers from 11 to 14 of 15. The contradiction and the wrong language are gone. Row-level chunks for process tables then fixed the retrieval miss: faithfulness 1.00, all 15 answers fully supported, and the answer to `gpke-lfa-schweigen` states the rule.
- **Next:** at run time, a Jev "is this sentence supported by passage [n]" check per citation would catch such answers before the user sees them.

## 6. Deterministic tools instead of model arithmetic

- **Why:** an LLM that counts working days or computes check digits gets them wrong in exactly the edge cases clerks care about:
  - year-end holiday chains;
  - Buß- und Bettag, which counts in one state but blocks the deadline nationwide;
  - IDs with letters.
- **Done:**
  - `calc_deadline` supports only 23 rules verified against the BNetzA PDFs and refuses anything else;
  - the live test `test_uncovered_deadline_is_not_guessed` pins the refusal;
  - the holiday list is hard-coded, and a dev-only test compares it with the `holidays` package for the next five years.
- **Risk:** regulation changes. New EDI@Energy formats arrive every April and October, and BK6-24-210 (MaBiS-Hub) will change processes. Each needs a re-verification of the rule table.

## 7. Edge cases handled (and pinned by tests)

- IDs with spaces or lower case; a 13-digit number starting 99/98 is an MP-ID, not a GLN.
- EDIFACT with a custom `UNA`, release characters (`?+`), line breaks and tabs, a missing final `'`, or no EDIFACT at all.
- An empty or missing knowledge base, a missing key, and provider errors (authentication, rate limit, timeout, credits, 5xx) both before and during streaming. A failed turn is never sent as history.
- Parallel `search_kb` calls keep their citation numbers apart.
- Greetings and one-word follow-ups are not refused as off-topic. German look-alikes ("Wie ignoriert der NB …") are not flagged as injections.

## 8. Cost, limits and access

- **Cost:** an answered question cost $0.0005–0.0019 in the demo rehearsal, depending on the number of searches. A refused message costs only its Jev check, a few hundredths of a cent. The sidebar shows tokens and cost per answer and per session.
- **Rate limit:** per browser session, so it resets on reload. There is no authentication.
- **Model availability is a dependency** (Sprint 1 review): a reseller can block or withdraw a model. Every helper call already failed soft (rewriter → original query, Jev → heuristics or fusion order, embeddings → BM25). The answer model now has a named fallback too: `anthropic/claude-haiku-4.5`, another provider family, ≈ $0.009 per question against ≈ $0.0005. It is tried only for a blocked, withdrawn or unknown model, and only before anything was streamed, so no tool runs twice; rate limits, timeouts and outages are not retried, because they would fail the same way or cost twice. The answer names the switch, and a live test checks that the key can use the fallback (#55).
- **For a real deployment:** user accounts, a per-user and per-key limit on the server, and a monthly cost cap.

## 9. Licensing is a product risk, not a footnote

The EDI@Energy documents are what clerks need most, and their publisher grants no licence; reuse in own products needs permission. For the course they stay local and are cited. A commercial pilot would need written permission from BDEW / Energie Codes und Services GmbH first. PyMuPDF is AGPL and would need replacing or licensing.

## 10. Multi-language is thin

Answers follow the question's language, but the knowledge base and the citations are German. An English-speaking user gets English text built from German passages. That is honest, but it is not a translated KB.

## 11. Rules change, and the app knows only one release

EDI@Energy publishes a new format release about twice a year, and BNetzA amends its determinations. The KB holds one release (valid from 01.10.2026), so today no answer can come from the wrong one. Added naively, a second release would break that: old and new passages are near-identical, the model isn't told today's date, and nothing maps a pasted message's version to its release, so an answer could cite the wrong release or mix two, exactly on the rules a clerk asks about because they changed. The chunks already carry `format_version` and `search_kb` can filter on it; what is missing is code that picks the release. The design (a release table, the release resolved from a date in the question, the message version or today's date, filtered by default and named in the answer) and the interim rule (replace the old release instead of adding the new one) are in [how to handle future updates](how-to-handle-future-updates.md), which also covers changed deadlines, the calendar, models, embeddings and libraries. Not a course requirement; filed under dev-plan › Later.

## Improvements, ranked by value for a real clerk

1. **Evaluation at scale:** the 15-question RAGAs set ([evaluation](evaluation.md)) grown with real clerk questions, including "not covered" ones, and run on every KB or prompt change.
2. **AHB rule checks per Prüfidentifikator** in `explain_edifact`. The tool would say *which* field is missing, not only that APERAK Z29 means "missing" (D5 option b).
3. **Automated KB updates** when a new format release is published, with a diff of changed rules, built on format-release selection (see 11 and [how to handle future updates](how-to-handle-future-updates.md)).
4. **More processes:** gas (GeLi Gas, WiM Gas) and EEG deadline variants.
5. **Accounts and server-side limits,** then a pilot with 3–5 metering point operators, once the licence question is solved.
6. **Calibration as a job,** not a one-off (see 4).
