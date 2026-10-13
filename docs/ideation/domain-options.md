# Domain Options (Phase 0 discussion)

Candidate domains for the Sprint 2 chatbot. The goal is a **real side-business MVP** that also meets every course requirement.
This is a discussion document: nothing here is decided yet. The winning option moves into `dev-plan.md` → Decisions.

> **Facts to verify:** legal names, thresholds and source licences below come from memory. Before committing to an option, check them with `mattpocock-skills:research`.

## Founder context

- 7 years in the German energy sector, as main developer and later CTO of a **Messstellenbetreiber (MSB)**. Customers were large industrial companies and high-turnover energy customers such as wind parks.
- No professional experience in e-commerce/marketing, immigration/study abroad or finance/tax. Those domains were explored as market ideas only.

## Evaluation criteria

From `dev-plan.md` Phase 0, plus two criteria that matter for a real business:

| Criterion | Question |
|---|---|
| Paying user | Who pays, and what painful problem does this solve for them? |
| Knowledge base | Can we legally source 20–200 quality documents? |
| Tools | Are there ≥3 genuinely useful domain tools? |
| Risk | How costly is a wrong answer? Are there legal limits on giving advice? |
| Freshness | Does the data change often? |
| Demo-ability | Can it be shown convincingly in a 5-minute review? |
| **Founder edge** | Does your background give a moat competitors lack? |
| **RAG fit** | Does the domain naturally need query translation and metadata-filtered retrieval? |

## Summary matrix

Scores run from 1 (weak) to 5 (strong). For Risk, a higher score means *lower* risk.

| # | Option | Paying user | KB | Tools | Risk | Freshness | Demo | Founder edge | RAG fit | **Total** |
|---|---|---|---|---|---|---|---|---|---|---|
| E1 | MaKo Copilot (metering and market communication) | 4 | 4 | 5 | 4 | 4 | 4 | **5** | 5 | **35** |
| E2 | Wind/PV park revenue and EEG advisor *(not proceeding)* | 4 | 4 | 5 | 3 | 5 | 5 | 4 | 4 | **34** |
| C1 | EU marketplace seller compliance assistant *(not proceeding)* | 4 | 4 | 4 | 3 | 4 | 4 | 1 | 4 | **28** |
| I1 | Germany skilled-immigration navigator *(not proceeding)* | 3 | 4 | 4 | 2 | 4 | 4 | 1 | 4 | **26** |
| F1 | Freelancer / Kleinunternehmer tax assistant (DE) *(not proceeding)* | 3 | 4 | 5 | 2 | 3 | 4 | 1 | 4 | **26** |

These scores are first impressions meant to start the discussion; adjust them as we talk.

---

## Energy

### E1. MaKo Copilot: market communication and metering-regulation assistant

**One-liner:** a domain expert in your pocket for German metering and market-communication (MaKo) processes. It answers "which process, which deadline, which message, why was it rejected?"

- **Paying user:** operations, back-office and IT teams at MSBs, DSOs (Stadtwerke), suppliers and their billing/IT service providers. There are several hundred market participants, each with staff who handle these processes daily.
- **Pain:** process rules (GPKE, WiM, MaBiS) and EDIFACT formats (MSCONS, UTILMD, APERAK, …) change on fixed release cycles. Rejected messages and missed deadlines cost money, and expert knowledge sits with a few senior people.
- **Knowledge base:** MsbG, relevant EnWG sections, BNetzA determinations (Festlegungen), BDEW application guides, and EDI@Energy message implementation guides.
  - ⚠️ Check the redistribution terms for the EDI@Energy and BDEW documents. Laws and BNetzA decisions are public.
- **Tools (≥3):**
  1. **EDIFACT explainer:** parses a pasted MSCONS/UTILMD message, labels its segments and flags obvious errors
  2. **MaLo/MeLo-ID validator:** checks the format and check digit of market and metering location IDs
  3. **Price-cap calculator (§30 MsbG):** gives the allowed metering charge per consumption band and device type
  4. **Process-deadline calculator:** computes deadlines for a process such as a supplier switch, accounting for working days and holidays
  5. *(Optional)* **Load-profile analysis:** takes an uploaded 15-min CSV and returns peak load, full-load hours and a chart
- **Advanced RAG fit:**
  - Query translation: users mix German jargon, abbreviations and English, so multi-query and step-back prompting help.
  - Structured retrieval: filter by document type (law, determination or guideline), format version and validity date.
- **Risk:** medium-low. The users are professionals, the answers are operational rather than legal advice, and the tool cites sources.
- **Freshness:** high. Format releases follow a fixed cycle and determinations are updated, which matches the "automated KB updates" (hard) optional task.
- **Demo:** paste a broken MSCONS, get an explanation and the relevant rule with a citation, then check an ID and compute a deadline.
- **Founder edge:** **very strong.** You have built exactly these systems.
- **Monetisation:** B2B SaaS per seat, or per company with an on-prem/private-cloud option. A later upsell is an API for validating messages in pipelines.
- **Open questions:** Are sources in German acceptable for the demo? Can the course reviewers follow a niche German domain? Is the target market large enough?

### E2. Wind/PV park revenue and EEG advisor

> **Status: not proceeding** (founder decision, 2026-10-13). Kept for reference only.

**One-liner:** helps operators of renewable plants understand and forecast their EEG/direct-marketing revenue.

- **Paying user:** operators of small and mid-size wind/PV parks, asset managers and smaller direct marketers.
- **Pain:** market-premium rules, negative-price rules, curtailment (Redispatch 2.0) compensation and changing spot prices make revenue hard to check.
- **Knowledge base:** EEG 2023, Redispatch 2.0 determinations, netztransparenz.de publications and BNetzA tender results.
- **Tools:**
  1. **Market-premium calculator:** uses the official monthly market values
  2. **Spot-price fetch:** a public energy-market data API such as Energy-Charts
  3. **Load-profile / generation analysis:** takes an uploaded 15-min data file
  4. **Negative-price hours check:** finds the hours affected by the negative-price rule
- **Advanced RAG fit:** structured retrieval by plant type, commissioning year and EEG version. The applicable rules depend on when a plant was commissioned.
- **Risk:** medium. A revenue estimate that users act on carries financial exposure.
- **Freshness:** very high (daily prices, monthly market values). This makes the "real-time data" option a strong fit.
- **Demo:** very strong visually, with charts of prices and production.
- **Founder edge:** strong, since these were your customers.
- **Monetisation:** subscription per plant/MW, or a lead-generation channel for direct marketers.
- **Open questions:** Do operators already get this from their direct marketer's portal? Can we use public data APIs commercially?

---

## E-commerce / marketing

### C1. EU marketplace seller compliance assistant

> **Status: not proceeding** (founder decision, 2026-10-13). Kept for reference only.

**One-liner:** a compliance copilot for small online sellers who sell in Germany and the EU on Amazon, Shopify or eBay.

- **Paying user:** small and mid-size online sellers and agencies that manage several shops.
- **Pain:** a growing list of obligations: packaging registration (VerpackG/LUCID), electronics (ElektroG), batteries, product safety (GPSR), EPR in other EU countries, OSS VAT, and legal texts and price display (PAngV).
- **Knowledge base:** official authority pages (ZSVR, stiftung ear, EU GPSR texts, BZSt OSS guidance) and marketplace policy pages.
  - ⚠️ Marketplace help pages are copyrighted, so we would need to summarise them rather than copy them in bulk.
- **Tools:**
  1. **Obligation checker:** returns the registrations needed for a given product category, countries and sales channel
  2. **OSS VAT calculator:** applies the destination-country VAT rate
  3. **Marketplace fee and margin calculator**
  4. *(Optional)* **EAN/GTIN check-digit validator**
- **Advanced RAG fit:** structured retrieval by country, product category and obligation type.
- **Risk:** medium. Fines and warning letters (Abmahnungen) are real, and legal-advice limits apply (RDG), so we would need disclaimers.
- **Freshness:** high, because EU rules keep arriving.
- **Founder edge:** low. No professional e-commerce experience.
- **Monetisation:** low-ticket SaaS, sold through agency or partner channels. There is competition from compliance service providers.

---

## Immigration / study abroad

### I1. Germany skilled-immigration navigator

> **Status: not proceeding** (founder decision, 2026-10-13). Kept for reference only.

**One-liner:** guides skilled workers and students through German visa and residence options (EU Blue Card, Chancenkarte, skilled-worker visa, student visa, recognition of qualifications).

- **Paying user:** individuals (B2C), or B2B: recruiting agencies, relocation firms, universities and employers who hire abroad. B2B is easier to monetise.
- **Pain:** confusing, frequently changing rules, conflicting forum advice and long waits at authorities.
- **Knowledge base:** AufenthG, the official make-it-in-germany.com portal, BAMF pages, Federal Foreign Office pages, and anabin for degree recognition.
- **Tools:**
  1. **Eligibility checker:** e.g. salary threshold for the Blue Card, or the Chancenkarte points calculation
  2. **Document checklist generator:** builds a checklist for the visa type the user names
  3. **Cost/timeline estimator**
  4. *(Optional)* **Degree-recognition lookup**
- **Advanced RAG fit:** structured retrieval by permit type, nationality group and validity date.
- **Risk:** **high.** A wrong answer can cost someone a visa. The German Legal Services Act (RDG) limits individual legal advice, so the product must stay informational.
- **Freshness:** medium-high, with yearly threshold updates and law reforms.
- **Founder edge:** low. No professional immigration experience.
- **Monetisation:** B2B licensing to recruiters and relocation agencies. B2C users have low willingness to pay and there are many free resources.

---

## Finance / accounting / tax

### F1. Freelancer and Kleinunternehmer tax assistant (Germany)

> **Status: not proceeding** (founder decision, 2026-10-13). Kept for reference only.

**One-liner:** helps freelancers and micro-businesses in Germany understand VAT, income-tax prepayments, simple profit calculation (EÜR) and deadlines.

- **Paying user:** freelancers and new founders, including expats unfamiliar with the German system. A possible B2B2C channel is co-working spaces, banks for freelancers, or tax firms that want first-line support.
- **Pain:** small-business rules (Kleinunternehmerregelung), VAT returns, reverse charge for foreign clients, and deductible expenses, all explained only in German.
- **Knowledge base:** UStG, EStG excerpts, BMF letters, the official ELSTER help pages and IHK guides.
- **Tools:**
  1. **Income-tax estimator:** uses the official §32a EStG formula
  2. **VAT calculator:** includes a reverse-charge check
  3. **Small-business threshold checker**
  4. **Tax-deadline calendar**
  5. *(Optional)* **Expense categorisation:** sorts an uploaded CSV into EÜR lines
- **Advanced RAG fit:** structured retrieval by tax year, tax type and business form.
- **Risk:** **high.** The Tax Advisory Act (StBerG) reserves individual tax advice for licensed advisors, so the product must stay informational.
- **Freshness:** medium, with yearly changes.
- **Founder edge:** low. No professional finance or tax experience.
- **Monetisation:** freemium B2C, or a partnership with a tax firm (lead generation). The market is crowded (accounting apps, online tax advisors).

---

## Initial recommendation (for discussion)

1. **E1, the MaKo Copilot.** It has the strongest moat (your CTO experience), professional users and lower liability. It also has the richest set of genuine tools, including the most demo-able one: paste a broken EDIFACT message and get it explained. Borrowing E2's load-profile analysis adds data visualisation.
2. **E2** is the runner-up if a flashier demo with live market data and charts matters more than the moat.

**Selected for brainstorming (2026-10-13):** E1, the MaKo Copilot. E2, C1, I1 and F1 are not proceeding.

## Questions to discuss per option

- Would you personally know 3–5 people who would pilot this? (This is the strongest signal for a side business.)
- Language: German UI and sources, English, or both? Multi-language is a hard optional task, so a bilingual product could count toward the bonus.
- Which source documents can you legally use, and do you already have any of them?
- How much time can you put into the project after the course ends?
