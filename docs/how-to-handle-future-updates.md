# How to handle future updates

The MaKo Copilot answers from rules that change: EDI@Energy publishes new format releases, BNetzA amends its determinations, and model providers change or withdraw models. This page lists what can change, what the app does about it today, and what to do (or build) when it happens.

Status: written 2026-10-22. Nothing here is built yet beyond what "Today" describes; the design in section 1 is a proposal (dev-plan › Later).

| What changes | How often | Today | Section |
|---|---|---|---|
| EDI@Energy format release (AHB, MIG, Prüfidentifikatoren) | usually twice a year | one release in the KB; no release selection | [1](#1-a-new-edienergy-format-release) |
| BNetzA process rules (GPKE, WiM, MaBiS) and deadlines | with each new determination | rule table in code, verified by hand | [2](#2-new-or-changed-process-rules-and-deadlines) |
| Working-day calendar | rarely (a new state holiday) | rules for all years; tool limited to 2025–2035 | [3](#3-the-working-day-calendar) |
| Chat, helper or decision models | any time (provider's choice) | settings in `.env`; automatic fallback for the answer model | [4](#4-model-changes) |
| Embedding model | when we choose | one Chroma collection per model | [5](#5-a-new-embedding-model) |
| Python libraries | any time | locked in `uv.lock` | [6](#6-library-updates) |

---

## 1. A new EDI@Energy format release

### Today

The knowledge base holds **one format release**: every EDI@Energy document is the one valid from 01.10.2026 (UTILMD AHB 2.2 / MIG S2.2, MSCONS AHB 3.2 / MIG 2.5, APERAK AHB 1.1 / MIG 2.2, Prüfidentifikatoren 4.0). So no question can get a rule from the wrong release.

The building blocks for more than one release exist:

| Building block | Where | What it does |
|---|---|---|
| Release metadata | `data/raw/manifest.yaml` | each EDI@Energy document has `format_version: "2026-10-01"` and `valid_from`; the ingest copies both onto every chunk |
| Release filter | `search_kb`'s `format_version` argument (`src/rag/search_tool.py`) | can restrict a search to one release; the model is told to "usually leave it empty" |
| Version in the text | each chunk's prefix, e.g. "UTILMD AHB Strom 2.2 › …" | the model sees which document a passage comes from |
| Message version | `explain_edifact` reads the UNH header (e.g. `APERAK:D:07B:UN:2.2`) | knows the MIG version of a pasted message |

### The risk with a second release

If the next release's PDFs are simply added next to the current ones:
1. **Both releases are retrieved.** Their passages are near-identical, so a search for "Z29" or "Lieferbeginn" returns a mix.
2. **The model cannot choose.** It is not told today's date, nothing tells it to resolve the release from the question, and the filter is left empty by design.
3. **A pasted message is not linked to its release.** No table maps "APERAK MIG 2.2" to "the release valid from 01.10.2026".

The likely result is an answer citing the wrong release, or mixing two. In this domain that is the worst case: a clerk asks about a rule precisely because it changed.

### Design: code picks the release, the model explains it

The same principle as for check digits and deadlines (decisions D5, D6): what must be exact is decided in code.

1. **Release table in code** (e.g. `src/tools/releases.py`): per format release its validity (from, until) and the AHB and MIG version of every message type. Cross-check it with `hupe1980/mako` `crates/edi-energy` before building (CLAUDE.md › Reference project). The industry names releases by start date, e.g. FV2310 (October 2023), FV2610 (October 2026).
2. **Resolve the applicable release**, in this order:
   1. a **date in the question** ("for a supply start on 01.05.2027") → the release valid on that date;
   2. a **pasted message** → its UNH version, looked up in the table;
   3. otherwise **today's date**, passed into the system prompt so the model knows it.
3. **Filter by default.** `search_kb` filters on the resolved release unless the model sets another one. With zero hits it retries without the filter and says so in the RAG steps, like the existing zero-hit fallback.
4. **Make it visible.** The answer names the release ("according to UTILMD AHB 2.2, valid from 01.10.2026"); **RAG steps** shows the release used and why (question date, message version, or today).
5. **Keep old releases.** Messages and disputes about past dates need them. Each release gets its own manifest entries and distinct file names (e.g. `utilmd-ahb-strom-2-2.pdf`, `utilmd-ahb-strom-2-3.pdf`).
6. **Evaluate the switch.** Add golden questions whose rule changed between releases (`eval/golden.yaml`) and check that the right release is cited; add offline tests for the resolution order.

### Procedure when a new release is published (once the design is built)

1. Download the new AHB, MIG and Prüfidentifikatoren PDFs from bdew-mako.de (its JSON index `/api/documents`).
2. Add one manifest entry per document with the new `format_version`, `valid_from` and URL; set `valid_until` on the old entries.
3. Add the release to the release table, cross-checked with mako.
4. `uv run python -m src.rag.sources`, then `uv run python -m src.rag.ingest`: the ingest embeds only the new documents (fingerprints, dev-plan 3.8). Run it detached (dev-plan › Risks).
5. Check the segment dictionary and structural checks in `src/tools/edifact.py` against the new MIGs (new segments, changed DTM formats), and the demo and fixture messages.
6. `uv run pytest`, `uv run pytest -m live`, then a RAGAs run (`docs/evaluation.md` › Reproduce).
7. Update `docs/embedding-benchmarks.md` (chunk counts) and the README's knowledge-base list.

**Until the design is built:** replace the old release instead of adding the new one (remove the old manifest entries; the ingest deletes their chunks), and switch on the switch date, so the KB never holds two releases at once.

---

## 2. New or changed process rules and deadlines

BNetzA changes GPKE, WiM and MaBiS by new determinations (today BK6-24-174, in force since 06.06.2025).

- **Knowledge base:** add or replace the PDFs in the manifest and re-ingest, as in section 1. Process-table chunking (one chunk per step) depends on the `Nr. | Aktion | Frist` table layout; check a few steps in the new PDF after the ingest.
- **`calc_deadline`:** its 23 rules are hand-verified rows in `src/tools/deadlines.py`, each with its source page. A changed deadline means:
  1. verify it from the page image, as in `docs/research/2026-10-13-1552-deadline-verification.md`, and cross-check with mako `crates/mako-fristen`;
  2. change the row and its source page, test-first (`tests/test_deadlines.py`);
  3. if old and new rules overlap in time, give each rule a validity range like the releases in section 1, so a past anchor date still uses the old rule.
- **Dates:** `SUPPORTED_YEARS` (`src/tools/deadlines.py`) starts in 2025 because the rules apply from BK6-24-174; a later determination moves that start.

---

## 3. The working-day calendar

`src/tools/mako_calendar.py` computes holidays from rules (fixed dates plus Easter offsets), so it works for any year. `calc_deadline` accepts anchor dates from 2025 to 2035 only.

- **Each year:** nothing to do; `tests/test_mako_calendar.py` cross-checks the next five years against the `holidays` package, so a new state holiday shows up as a failing test.
- **A new state holiday** (as Berlin's 08.03 in 2019 and Mecklenburg-Vorpommern's in 2023): add it to `FIXED` with the states, and a test.
- **One-off holidays** (e.g. Berlin's 08.05.2025) are not modelled yet (code review 2026-10-20, M9); they need a separate table.
- **Before 2036:** extend `SUPPORTED_YEARS`.

---

## 4. Model changes

Models are settings, not code: `ANSWER_MODEL`, `HELPER_MODEL`, `DECISION_MODEL` and `ANSWER_FALLBACK_MODEL` in `.env` (`src/config.py`).

| Event | What happens today | What to do |
|---|---|---|
| The answer model is withdrawn or blocked | automatic switch to `ANSWER_FALLBACK_MODEL` (`anthropic/claude-haiku-4.5`); the answer names the switch (7.10) | pick a new default; add its price to the price table (`src/observability.py`); a test fails for any selectable model without a price |
| A new answer model | selectable in the sidebar once listed | add it with its price; run the live tests and RAGAs |
| The helper model changes | query rewriting may change | run the retrieval check (`python -m eval.check_retrieval`) and RAGAs |
| Jev (decision model) changes version | guard and grading scores may shift | **re-calibrate the thresholds**: `guard_injection_threshold`, `guard_off_topic_threshold` (on `tests/security_prompts.py`) and `retrieval_min_grade` (dev-plan › Decisions › Guard thresholds, Retrieval thresholds); `langchain-typesafe` is pinned to an alpha |

---

## 5. A new embedding model

Each embedding model has its own Chroma collection, so a switch never mixes vectors.

1. Set `EMBEDDING_MODEL` in `.env`.
2. Re-ingest (about an hour). Note: `index_state.json` is shared by all collections, so switching back to an earlier model re-embeds everything (dev-plan › Deferred review findings, 6.7).
3. **Re-calibrate `retrieval_min_score`**: every model has its own cosine scale (e5 0.75, Qwen 0.50); measure top-1 scores of the golden and off-topic questions as in 6.7.
4. Run RAGAs; answer relevancy uses the app's embeddings, so its scale changes with the model (`docs/evaluation.md`).

---

## 6. Library updates

All versions are locked in `uv.lock` (`eval/uv.lock` for the scorer).

1. `uv lock --upgrade` (or `uv lock --upgrade-package <name>`), then `uv sync`.
2. `uv run pytest`, then `uv run pytest -m live`.
3. Watch the known sensitive spots: `langchain-typesafe` (alpha, pinned exactly), ragas (isolated in `eval/` because it would downgrade `openai`), Streamlit (the UI tests use `AppTest`), `pymupdf4llm` (a change in extraction changes the chunks; re-ingest and compare chunk counts).

---

## After any update

- [ ] `uv run pytest` green
- [ ] `uv run pytest -m live` green (costs a few cents)
- [ ] RAGAs run compared with the last result in `eval/results/` (≈ $1–2)
- [ ] `dev-plan.md` updated (a task with its issue, the decision recorded)
- [ ] Docs that quote versions, counts or thresholds updated: README, `docs/embedding-benchmarks.md`, `docs/default-settings.md`, `CONTEXT.md`
