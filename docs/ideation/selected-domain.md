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

1. **Primary first user (open, see below).**
2. Language: German UI and sources, English, or bilingual? Multi-language is a hard optional task.
3. Can the course reviewers follow a niche German domain? This affects demo framing and whether English summaries are needed.
4. Which source documents can be used legally, and does the founder already have any of them?
5. Pilot users: can the founder name 3–5 people or companies who would try it?
6. Which tools are in the MVP, and which come later?
7. Is the target market large enough, and how much time is available after the course?

## Resume here

**Current question: who is the primary first user?** This sets the knowledge base and the tool focus.

| Option | Persona | Typical question | Focus |
|---|---|---|---|
| **A** *(recommended)* | MaKo clerks at an MSB or DSO, the day-to-day operators | "Why did this UTILMD get an APERAK rejection?" "What's the deadline for this switch?" | GPKE/WiM process rules, deadlines, rejection explanations |
| B | Developers and IT providers who implement the EDIFACT formats | "What changed in MSCONS in the latest release?" "Is this segment mandatory here?" | MIG/AHB docs, the EDIFACT parser |
| C | Metering business and management staff at an MSB | MsbG obligations, smart-meter rollout quotas, price caps (§30), §14a | Law and BNetzA determinations, calculators |

**Why A is recommended:** it is the largest group of people doing repetitive, painful lookups, so it has the clearest per-seat willingness to pay. B's EDIFACT explainer can still be the standout tool, because pasting a rejected message and getting it explained is the best demo.

**Question to the founder:** which group was the most painful bottleneck when you were CTO, and who would you sell to first?
