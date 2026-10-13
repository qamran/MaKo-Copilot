# Selected Domain: E1, the MaKo Copilot

The working document for the chosen domain. A new session should resume brainstorming from **[Resume here](#resume-here)**.

> **Facts to verify:** law names, process names, format details and source licences below come from memory. Check them with `mattpocock-skills:research` before relying on them.

## The idea

**One-liner:** a domain expert in your pocket for German metering and market-communication (MaKo) processes. It answers "which process, which deadline, which message, why was it rejected?"

- **Paying user (candidates):** operations, back-office and IT teams at MSBs, DSOs (Stadtwerke), suppliers, and their billing/IT service providers.
- **Pain:**
  - Process rules (GPKE, WiM, MaBiS) and EDIFACT formats (MSCONS, UTILMD, APERAK, …) change on fixed release cycles.
  - Rejected messages and missed deadlines cost money.
  - Expert knowledge sits with a few senior people.
- **Knowledge base (candidates):** MsbG, relevant EnWG sections, BNetzA determinations (Festlegungen), BDEW application guides, EDI@Energy message implementation guides (MIG) and application handbooks (AHB).
  - ⚠️ Check the redistribution and licence terms for the EDI@Energy and BDEW documents. Laws and BNetzA decisions are public.
- **Tool candidates (≥3 required):**
  1. **EDIFACT explainer:** parses a pasted MSCONS/UTILMD message, labels its segments and flags obvious errors
  2. **MaLo/MeLo-ID validator:** checks the format and check digit of market and metering location IDs
  3. **Price-cap calculator (§30 MsbG):** gives the allowed metering charge per consumption band and device type
  4. **Process-deadline calculator:** computes deadlines for a process such as a supplier switch, accounting for working days and holidays
  5. *(Optional)* **Load-profile analysis:** takes an uploaded 15-min CSV and returns peak load, full-load hours and a chart
- **Advanced RAG fit:**
  - Query translation: users mix German jargon, abbreviations and English, so multi-query and step-back prompting help.
  - Structured retrieval: filter by document type (law, determination or guideline), format version and validity date.
- **Founder edge:** very strong. The founder was main developer and later CTO of a Messstellenbetreiber for 7 years and has built these systems.
- **Risk:** medium-low. The users are professionals, the answers are operational rather than legal advice, and the tool cites sources.
- **Freshness:** high. Format releases follow a fixed cycle, which fits the "automated KB updates" (hard) optional task.
- **Demo:** paste a broken MSCONS, get an explanation and the relevant rule with a citation, then check an ID and compute a deadline.
- **Monetisation:** B2B SaaS per seat, or per company with an on-prem/private-cloud option. A later upsell is an API for validating messages in pipelines.

## Open questions

Work through these one at a time during brainstorming.

1. ~~Primary first user~~ **Answered 2026-10-13: A, MaKo clerks at MSBs and DSOs** (the day-to-day operators). The KB centres on GPKE/WiM process rules, deadlines and APERAK rejection explanations. The EDIFACT explainer stays in as the demo tool.
2. ~~Language~~ **Answered 2026-10-13: option 1.** German KB (originals); each answer uses the language of the question (DE or EN) and keeps German terms (MaLo, APERAK, GPKE); English UI labels. Counts toward the "multi-language" hard optional task.
3. ~~Can reviewers follow a niche German domain?~~ **Mostly covered by answer 2:** the demo runs in English. A short glossary or help panel for the German terms is still worth considering.
4. ~~KB sources~~ **Answered 2026-10-13: public documents only.** BNetzA determinations (GPKE, WiM, MaBiS), the EDI@Energy MIG/AHB for UTILMD, MSCONS and APERAK (current release), and the MsbG. The KB is private and local (no redistribution), with a source and licence table in `data/raw/SOURCES.md`. The founder has no documents, notes or runbooks, only domain knowledge, so demo and eval messages (e.g. broken MSCONS, APERAK cases) will be **synthetic**, written from that knowledge.
5. Pilot users: can the founder name 3–5 people or companies who would try it? *(Business question; does not block the course MVP, deferred.)*
6. ~~MVP tools~~ **Answered 2026-10-13: tools 1–3.** (1) EDIFACT/APERAK explainer (headline demo), (2) MaLo/MeLo-ID validator, (3) process-deadline calculator. The §30 price cap and load-profile analysis come later.
7. ~~Time budget~~ **Answered 2026-10-13: course only for now; budget ~5 working days of effort** (an estimate, not a fixed calendar). Market size is deferred.

## Resume here

**Decided (2026-10-13):** user, language, KB sources, MVP tools, budget, architecture A, D0 licence handling (local, course-only use). The roadmap with design decisions D1–D9 is in `dev-plan.md` task 0.2. Ask **one decision at a time**.

D1 decided: local `multilingual-e5-base`.

D2 decided: `anthropic/claude-haiku-5.5` for helper and answer calls, as two `.env` settings.

D3 decided: `pymupdf4llm` → heading-based split, with manifest metadata (`data/raw/manifest.yaml`).

D4 decided: the agent fills the filter args on `search_kb`; the artifact carries the intermediate steps.

D5 decided: option a (structural checks + segment dictionary); b (Prüfi-specific AHB rules) and c (LLM interpretation for unknown segments) are listed as possible extensions.

D6 decided: option b (GPKE non-EEG + WiM metering-operator change); `validate_id` per research.

D7 decided: layout A (chat with inline expanders for RAG steps, sources and tool cards; sidebar with toggles, cost and example prompts).

D8 decided: option a (heuristics + Haiku classifier per user message), plus the shared validation, delimiting and error-handling measures.

D9 decided: option a (offline unit tests + opt-in live suite).

**All design decisions D0–D9 are made.** Next: glossary (`CONTEXT.md`), then the spec in `docs/superpowers/specs/`; see `dev-plan.md` Next steps.
