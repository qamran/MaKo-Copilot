# Tool calling: the four tools

The MaKo Copilot's agent has four tools. One searches the knowledge base; three are deterministic domain tools that compute answers a language model should not guess: check digits, working-day deadlines and EDIFACT structure.

| Tool | Answers | File |
|---|---|---|
| [`search_kb`](#1-search_kb-knowledge-base-search) | "What does the rule say?" | `src/rag/search_tool.py` |
| [`validate_id`](#2-validate_id-market-id-checker) | "Is this ID valid?" | `src/tools/ids.py` |
| [`calc_deadline`](#3-calc_deadline-process-deadlines) | "By when must this step happen?" | `src/tools/deadlines.py` |
| [`explain_edifact`](#4-explain_edifact-edifact-message-explainer) | "What is in this message, and what is wrong with it?" | `src/tools/edifact.py` |

The course brief asks for at least three tools relevant to the domain; the three domain tools meet it, and `search_kb` makes retrieval a tool too. Every example prompt below was checked against the tool code on 2026-10-22; more variations, two prompts each, are in [supported queries](supported-queries.md).

## How tool calling works here

1. **One agent, four tools.** `src/agent.py` builds a LangChain `create_agent` with `TOOLS = [search_kb, validate_id, calc_deadline, explain_edifact]` and the answer model from OpenRouter (default `openai/gpt-6-luna`).
2. **The model chooses.** Each tool is a LangChain `@tool` with a Pydantic args schema. The tool's docstring and the field descriptions tell the model when to use it and how to fill the arguments. The system prompt adds the rules: always use a tool for check digits and working days, never count them yourself.
3. **Two outputs per call** (`response_format="content_and_artifact"`):
   - *content*: plain text for the model to read and cite;
   - *artifact*: structured data for the UI (`ToolRecord` for the domain tools, `RetrievalResult` for `search_kb`).
4. **Errors are answers, not crashes.** A tool that cannot do its job returns a string starting with `Error:` (and `ok=False` in its record), so the model can explain the problem to the user. Example: [a failed `calc_deadline` call](#3-calc_deadline-process-deadlines) for a date in 2024.
5. **Middleware around every call** (`src/agent.py`):
   - `time_tools` measures each call's duration for the tool card;
   - `search_cap` limits `search_kb` to *Searches per question* calls per turn (sidebar, 1–8, default 4); after that the model answers from the passages it already has.
   - `MAX_STEPS = 40` is the safety net for the whole loop.
6. **The UI shows every call.** Under each answer, **Tool calls (n)** lists each tool with its name, duration, arguments and result; `search_kb`'s details are in **RAG steps** and **Fundstellen** (sources). While the agent works, a status box shows the running step.

The agent may call several tools in one turn, in sequence (EDIFACT parse, then a rule lookup) or in parallel (two searches).

---

## 1. `search_kb`: knowledge-base search

**Purpose:** find the passages in the official documents that answer a question, so the answer can cite them as `[1]`, `[2]`, …

**Arguments** (`SearchKbArgs`):

| Argument | Type | Filled by the model when … |
|---|---|---|
| `query` | text, required | always: what to look up, in German or English; codes like Z29 or 55001 kept exactly |
| `message_type` | `UTILMD`, `MSCONS`, `APERAK` or empty | the question is about one EDIFACT message type |
| `doc_type` | `law`, `festlegung`, `mig`, `ahb`, `overview` or empty | the question clearly targets one kind of document (e.g. `ahb` for APERAK error codes) |
| `format_version` | date or empty | a specific format release is asked for (usually empty) |

The sidebar switches (query rewriting, metadata filters, hybrid search, relevance grading) and **Passages per search** reach the tool as runtime settings, not as arguments.

**What it does, step by step** (`search_kb` in `src/rag/search_tool.py` → `search()` in `src/rag/retriever.py`). Numbers are the defaults: all four switches on, **Passages per search** 6, candidate pool 15.

*Before the search (agent loop, `src/agent.py`):*

| # | Step | What happens | Runs on |
|---|---|---|---|
| 0a | The agent decides to search | the answer model writes the tool call: `query` plus optional filters | model call (answer model) |
| 0b | Search limit | `search_cap` counts this turn's searches; past *Searches per question* (default 4) the call is blocked and the model answers from what it has | laptop |
| 0c | Timer | `time_tools` starts measuring the call's duration for the tool card | laptop |

*Inside the search:*

| # | Step | What happens | Runs on |
|---|---|---|---|
| 1 | Filters | the model's filters are used only if **Metadata filters** is on and the model set any | laptop |
| 2 | Query translation | the helper model (`src/rag/query_translation.py`) returns 3 **German** rewrites: abbreviations expanded (LFW → Lieferantenwechsel), the formal terms of the determinations, and a step-back query naming the general rule; with the original, **at most 4 queries**. A failed call continues with the original alone. | model call (helper) |
| 3 | Vector search, per query | the query is embedded by Qwen with a task instruction in front (**one call per query**); Chroma returns the **30 nearest chunks** (2 × pool) matching the `where` filter; hits below the cosine floor (**0.50**) are dropped. A failed embedding call switches the rest of the search to BM25 only. | model call (embedding) + laptop (Chroma) |
| 4 | Keyword search, per query | BM25 over `chunks.jsonl`, also 30 deep, same filters (`src/rag/bm25.py`) | laptop |
| 5 | Zero-hit fallback | if nothing at all was found with filters, steps 3–4 run again without them (another round of embedding calls) | laptop + model calls |
| 6 | Fusion | up to 8 ranked lists (4 queries × vector and BM25) merged by Reciprocal Rank Fusion: a chunk ranked high in many lists wins | laptop |
| 7 | Candidate pool | the fused **top 15**, plus the **top 3 of every single list** that fusion ranked lower (so a passage only BM25 finds is not outvoted); at most 32 | laptop |
| 8 | Relevance grading | Jev scores all candidates against the question **in one request** (rubric 0–3, `src/rag/grading.py`); grades below **0.9** are dropped; the rest are re-sorted by grade (ties keep the fusion order). A failed call falls back to the fusion order. | model call (Jev) |
| 9 | Step cap and cut | at most **2 pieces of one process step** (one long GPKE step has 11), then the **best 6** are kept | laptop |

*After the search:*

| # | Step | What happens | Runs on |
|---|---|---|---|
| 10 | Citation numbers | numbering continues after earlier searches in the same turn (`[7]`, `[8]`, …); parallel searches each reserve a block of 6 | laptop |
| 11 | Untrusted-data wrapping | each passage goes into a `<quelle id="n" title=… section=… page=…>` block; `<quelle` text inside the PDF text is defused (`format_context` in `src/rag/answer.py`) | laptop |
| 12 | Two outputs | the passages go back to the model as text; the full record goes to the UI (below) | laptop |

**Switches off:** **Query rewriting** off skips step 2 (one query). **Metadata filters** off ignores the model's filters. **Hybrid search** off skips step 4 (vector only). **Relevance grading** off skips steps 7–8: each list is cut to 12 (2 × 6) and the fusion order is final.

**Cost of one default search:** at least 6 calls over the internet (1 rewrite, up to 4 query embeddings, 1 Jev request; up to 4 more embeddings on a zero-hit fallback), plus the answer model's call that triggered it. Where the time goes, from one traced run (the worked example below): the **query embeddings dominate** (21.0 of 28.4 s), then the rewrite (5.9 s) and Jev (0.6 s); the local work is under 1 s (Chroma 14–42 ms per lookup once open, BM25 8–19 ms). Earlier runs recorded 3–9 s per graded search (dev-plan › Decisions › Ranking details), so embedding latency varies a lot; embedding all queries in one call is listed under dev-plan › Later.

**Fails soft:** a failed rewrite, embedding or grading call never ends the search; it continues with what is left, and **RAG steps** marks the skipped stage with the reason.

**Worked example: "What does APERAK error code Z29 mean?"** (a sample prompt; one real run on 2026-10-22 with the default settings, traced step by step; another run can differ in the rewrites, timings and grades)

| # | Step | What happened |
|---|---|---|
| 0a | Agent decides to search | the answer model called `search_kb(query="APERAK error code Z29 meaning", message_type="APERAK", doc_type="ahb")`; the query stayed English, with the code Z29 kept exactly, and the model set two filters on its own |
| 0b | Search limit | search 1 of 4 allowed this turn: passed |
| 0c | Timer | the tool card later showed **28.4 s** |
| 1 | Filters | **Metadata filters** on, so the search was limited to `message_type = APERAK` and `doc_type = ahb` (the APERAK AHB) |
| 2 | Query translation | 5.9 s; three German rewrites joined the original: "Was bedeutet der Fehlercode Z29 in einer APERAK (Anwendungsfehler- und Empfangsbestätigung)?", "EDI@Energy-Nachrichtenbeschreibung APERAK: Fehlercode Z29, Fehlertext und Fehlerkategorie" and the step-back "Wie werden Fehler in APERAK-Nachrichten im Rahmen der Marktkommunikation gemeldet und interpretiert?" |
| 3 | Vector search | 4 queries × 30 hits = **120 vector hits**; the 4 embedding calls took 5.8, 9.4, 1.5 and 4.2 s; the Chroma lookups 0.83 s (first, opening the index), then 14–42 ms |
| 4 | Keyword search | 4 × 30 = **120 BM25 hits**, 8–19 ms per query |
| 5 | Zero-hit fallback | not needed: the filtered search found hits |
| 6 | Fusion | the 8 lists merged by RRF into one ranking of every distinct chunk |
| 7 | Candidate pool | fused top 15 + 8 passages that were top 3 in one list but ranked lower = **23 candidates** |
| 8 | Relevance grading | one Jev request, 0.56 s; top grades 2.98 (§2.1.2.1 "Ortsangabe des AHB-Fehlers"), 2.97 (§4.3 the error-code table), 2.95 (§2.1.2.2); **2 dropped** below 0.9 (grades 0.85 and 0.76); the 21 left re-sorted by grade |
| 9 | Step cap and cut | no process tables in the APERAK AHB, so nothing capped; the **best 6** kept: pages 12, 41, 12, 28, 35, 4 with grades 2.98, 2.97, 2.95, 2.45, 1.43, 1.42 (their fusion ranks were 1, 4, 8, 3, 10, 14, so grading reordered them) |
| 10 | Citation numbers | first search of the turn, so `[1]`–`[6]` |
| 11 | Wrapping | passage 1 went to the model as `<quelle id="1" title="APERAK AHB 1.1" section="APERAK Anwendungshandbuch › 2.1.2.1 Ortsangabe des AHB-Fehlers" page="12">` … "Z29 Erforderliche Angabe für diesen Anwendungsfall fehlt" … `</quelle>` |
| 12 | Outputs | the answer: Z29 means **"Erforderliche Angabe für diesen Anwendungsfall fehlt"** (a required segment group, segment or data element is missing) `[2]`, with the error location given in the FTX segment `[1][3]`; **RAG steps** showed the 4 queries, the filters, 120 + 120 hits, 23 candidates and the grades; **Fundstellen** listed the 6 passages. The whole turn: 32.6 s, $0.0013. |

**Output:** numbered passages for the model; for the UI (`RetrievalResult`): the queries, the filters used and whether the fallback ran, hit counts per method, candidate count, grades and how many were dropped, pieces capped per step, each passage's fusion rank, and any errors. They fill **RAG steps** and **Fundstellen**.

**Covers:** GPKE, WiM, MaBiS (BNetzA), UTILMD, MSCONS and APERAK guides (AHB/MIG), the Prüfidentifikatoren list, and the MsbG. Numbers: [embedding benchmarks](embedding-benchmarks.md).

**Example prompts:**

| Prompt | What to expect |
|---|---|
| What does APERAK error code Z29 mean? | One search; the answer: a required item for the use case is missing, cited from the APERAK AHB |
| Was ist eine Marktlokation (MaLo) und wer vergibt die MaLo-ID? | German answer with citations from GPKE and the MaLo definitions |
| In a supplier switch, what happens if the old supplier doesn't answer the DSO in time? | The GPKE rule that silence counts as consent, cited with its process step |
| What process does Prüfidentifikator 55001 stand for? | Lookup in the Prüfidentifikatoren list (`doc_type = overview`) |

---

## 2. `validate_id`: market-ID checker

**Purpose:** check the format and check digit of a German market-communication ID. A language model computes check digits unreliably, so the prompt forbids it.

**Arguments** (`ValidateIdArgs`): `identifier`, the ID exactly as the user wrote it (at most 100 characters; spaces are removed, letters upper-cased).

**What it checks** (`check_id`):

| ID type | Format | Check |
|---|---|---|
| MaLo-ID (market location) | 11 digits, first 1–9 | BDEW check digit (§8.1: odd sum + 2 × even sum; **not Luhn**); issuer BDEW (4–9) or DVGW (1–3) |
| MP-ID (market-partner code) | 13 digits starting 98 or 99 | same BDEW check digit; 99 = electricity, 98 = gas |
| GLN | 13 digits | GS1 check digit |
| NeLo, NeBe, TR, SR and resource IDs | 11 characters, first letter A–F | BDEW §8.2: letters replaced by their ASCII values |
| Paket-ID | `P9` + 9 characters | as above |
| MeLo-ID (metering location) | 33 letters and digits | length and characters only: its structure is in a paid VDE standard |

**Output:** ID, type, valid yes/no with the reason (e.g. "check digit is 2, expected 1"), issuer and source (BDEW guide "Identifikatoren in der Marktkommunikation" v1.2).

**Errors:** an empty or unknown format returns *invalid* with the list of formats it expected; this is a result, not a failure.

**Example prompts:**

| Prompt | Tool result |
|---|---|
| Ist 41373559242 eine gültige MaLo-ID? *(example button)* | MaLo-ID, **invalid**: check digit is 2, expected 1 |
| Is 41373559241 a valid MaLo-ID? | MaLo-ID, **valid**, issuer BDEW |
| Is E1234567891 a correct NeLo-ID? | NeLo-ID, **valid** |
| Check 9900000000011. Is it an electricity or a gas code? | MP-ID, **valid**, BDEW (Strom) |
| Is DE0001234567890000000000000000001 a valid MeLo-ID? | MeLo-ID, valid length and characters; structure not verified |

---

## 3. `calc_deadline`: process deadlines

**Purpose:** compute a GPKE or WiM deadline (electricity, non-EEG) on the MaKo working-day calendar, and show which days it skipped.

**Arguments** (`CalcDeadlineArgs`):

| Argument | Type | Meaning |
|---|---|---|
| `rule` | one of 23 rule keys | which deadline; the schema lists every key with its label and anchor, so the model picks from the list |
| `anchor_date` | date `YYYY-MM-DD` | the date the rule counts from, e.g. the desired start of supply or the day a message arrived (ÜT) |

**Rules covered** (`RULES`, each with its page in BNetzA BK6-24-174):
- **WiM** metering-operator change: registration (15 working days before; 7 for a first installation), the DSO's reply, the ±9-working-day implementation window, the overall-process notice, failure notice, termination reply, deregistration and its reply, obligation request, device takeover (offer, order, confirmation).
- **GPKE** supplier switch: supply-start registration and the reply times of the new supplier, old supplier and DSO (with clock times such as 11:00), supply-end deregistration and replies.

**Working day:** not Saturday or Sunday, not 24.12 or 31.12, and not a public holiday in **any** German state (hard-coded union of all 16 states, `src/tools/mako_calendar.py`; cross-checked against the `holidays` package by a test).

**Output:** the latest (and, for windows, earliest) date or date-time, the skipped non-working days with their reason, the source page, and the assumptions (ÜT = day of receipt per AS4 receipt).

**Errors and limits:**
- years outside 2025–2035 return `Error: …` (the rules apply from 2025);
- EEG variants, gas processes (GeLi Gas, WiM Gas), new installations and default supply are not covered; the docstring tells the model to say so instead of picking a different rule.

**Example prompts:**

| Prompt | Tool result |
|---|---|
| Bis wann muss ein neuer Messstellenbetreiber die Anmeldung beim NB einreichen, wenn der Wechsel zum 01.12.2026 gelten soll? *(example button)* | `wim.anmeldung`: latest **Mo 09.11.2026** (15th working day before 01.12.2026); skips weekends and Buß- und Bettag (SN) |
| The new supplier wants to start supply on 01.01.2027. When must the registration reach the DSO at the latest? | `gpke.anmeldung`: latest **Tue 29.12.2026** (the day before the last working day, 30.12.2026) |
| A registration arrived on 03.11.2026. By when must the DSO confirm or reject it? | `gpke.lieferbeginn.antwort_nb`: **Wed 04.11.2026, 11:00** German time |
| The change was confirmed for 01.02.2027. In which window must the meter be taken over or replaced? | `wim.korridor`: from **Tue 19.01.2027** to **Fri 12.02.2027** (±9 working days) |
| What is the deadline for a gas supplier switch under GeLi Gas starting 01.01.2027? | No tool call or a refusal: gas processes are not covered, and the answer says so |
| By when must a new metering operator register with the DSO if the change should apply from 01.12.2024? | **A failed call** (below) |

**Example of a failed call.** The prompt above asks for a date before the rules apply. The model calls `calc_deadline(rule="wim.anmeldung", anchor_date="2024-12-01")`, and the tool returns, instead of raising an exception:

```text
Error: the verified rules apply from 2025 (BK6-24-174); 2024 is outside 2025–2035.
```

- The **Tool calls** card shows the call with its arguments, this text as the result, and **"⚠️ failed"** next to the tool name (from `ok=False` in its `ToolRecord`).
- The model reads the error like any other tool result and explains it: the deadline cannot be computed for 2024, because the verified rules (BK6-24-174) only apply from 2025. It does not guess a date.
- The turn goes on normally; nothing crashes. The same holds for a year after 2035 (e.g. a supply start on 01.01.2037).

The tool output was checked by calling the tool directly on 2026-10-22; the answer's wording comes from the model and varies.

---

## 4. `explain_edifact`: EDIFACT message explainer

**Purpose:** parse a pasted EDIFACT message (UTILMD, MSCONS, APERAK), label every segment and find structural errors. The tool says *what* is in the message; `search_kb` then finds *which rule* applies (decision D5).

**Arguments** (`ExplainEdifactArgs`): `message`, usually **empty**. The tool reads the paste straight from the user's latest message (from `UNA`/`UNB` to the last segment terminator), so the model cannot mistype a long message. If the model passes its own copy and it differs, the pasted text wins and a note says so.

**What it checks** (`analyse`):

| Check | Severity |
|---|---|
| UNH present; every UNH has a UNT | error |
| UNT segment count matches the real count (UNH to UNT) | error |
| UNT reference = UNH reference; UNZ reference = UNB reference; UNZ message count | error |
| Envelope UNB … UNZ complete | warning |
| DTM dates match their format code (303 expected; 203 flagged as legacy; offset should be +00) | error / warning |
| IDs inside the message (via `check_id`) | error |
| Line breaks inside a segment, text after the last terminator | warning / error |
| Message type outside UTILMD/MSCONS/APERAK | info (generic checks only) |

For an APERAK it also extracts the error codes (`ERC`), their free texts (`FTX`) and the references to the rejected message (`RFF`).

**Output:** message type and version, Prüfidentifikator, findings, the labelled segments, and the APERAK details; the agent explains them and looks up error codes with `search_kb`.

**Errors and limits:** text that is not EDIFACT, or a message over 50,000 characters, returns `Error: …`. The chat's input limit for an EDIFACT paste is 20,000 characters. It checks structure, not the AHB rules of each Prüfidentifikator (a possible extension, D5 b).

**Example prompts** (demo files in `data/demo/`; open one, copy its content, paste it after the question):

| Prompt | Tool result |
|---|---|
| Warum wurde meine Nachricht abgelehnt? + `aperak_z29_ablehnung.edi` *(example button)* | APERAK 2.2, no structural findings, error code **Z29** with the text "Angabe in SG4 LOC fehlt" and the references; the agent then searches Z29 |
| Why might this MSCONS be rejected? + `mscons_falsche_segmentanzahl.edi` | MSCONS 2.5, **error**: UNT says 14 segments, the message has 15 |
| Explain this UTILMD message segment by segment: + `utilmd_lieferbeginn.edi` | UTILMD with every segment labelled (NAD, LOC, RFF, DTM …) and its IDs checked |

---

## Prompts that use more than one tool

| Prompt | Tools |
|---|---|
| Is 51234567895 a valid MaLo-ID, and if so, by when must the registration for a supply start on 01.01.2027 arrive? | `validate_id` + `calc_deadline` |
| Explain this APERAK and quote the AHB rule it refers to. + `aperak_z29_ablehnung.edi` | `explain_edifact` + `search_kb` |
| Bis wann muss ein neuer Messstellenbetreiber die Anmeldung beim NB einreichen, wenn der Wechsel zum 01.12.2026 gelten soll? | `search_kb` + `calc_deadline` (the README screenshot shows both cards) |

The model, not the prompt, decides which tools to call; another answer model may choose differently. The live tests (`uv run pytest -m live`) check the tool choice for the golden questions.

## Tests

| Tool | Offline tests |
|---|---|
| `search_kb` | `tests/test_search_tool.py`, `tests/test_retriever.py`, `tests/test_bm25.py` |
| `validate_id` | `tests/test_ids.py` |
| `calc_deadline` | `tests/test_deadlines.py`, `tests/test_mako_calendar.py` |
| `explain_edifact` | `tests/test_edifact.py` (with the `hupe1980/mako` fixtures in `tests/fixtures/edifact/`) |
