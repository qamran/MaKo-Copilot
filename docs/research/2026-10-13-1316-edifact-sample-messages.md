# EDIFACT sample messages: research notes (2026-10-13)

Primary-source research for the `explain_edifact` tool of the MaKo Copilot. The tool parses pasted UTILMD, MSCONS and APERAK messages, labels the segments and runs structural checks: the UNT segment count, the UNH/UNT and UNB/UNZ reference match, and the DTM format codes.
All facts below were read directly from the source on 2026-10-13: the PDFs from bdew-mako.de, the GitHub API, and the raw files in each repository. When a statement is my interpretation rather than the source's wording, it is marked **(interpretation)**. None of this is legal advice.

Reference release (valid from 01.10.2026): UTILMD MIG Strom S2.2 / AHB Strom 2.2, MSCONS MIG 2.5 / AHB 3.2, APERAK MIG 2.2 / AHB 1.1, CONTRL MIG 2.0b / AHB 1.0, Allgemeine Festlegungen (AF) 6.1d. See [2026-10-13-1254-mako-facts-and-licences.md](2026-10-13-1254-mako-facts-and-licences.md).

---

## Summary

| # | Source | Has samples? | Message types / versions | Licence | Usable how | Confidence |
|---|---|---|---|---|---|---|
| 1 | **EDI@Energy MIGs** (UTILMD S2.2, MSCONS 2.5, APERAK 2.2, CONTRL 2.0b) on bdew-mako.de | **Partial.** One `Beispiel:` line or block per segment, no complete message. | Current release | None. The "Rechtliches" page forbids copying, redistribution and use in own products. | **Local only** (for reading and the RAG KB). Quote at most a few segments with attribution. | verified |
| 2 | **EDI@Energy AHBs** (UTILMD 2.2, MSCONS 3.2, APERAK 1.1) | **Fragments only.** Small worked examples inside the prose. | Current release | as 1 | Local only | verified |
| 2b | **EDI@Energy Anwendungshilfe "Beispiele von Berechnungsformeln für das Solarpaket 1" 1.1** (fileId 11113) | **Yes, but UTILTS only.** 4 complete UNH…UNT messages, no UNB/UNZ. | UTILTS D.18A 1.1c (out of scope) | as 1 | Local only | verified |
| 3 | **Allgemeine Festlegungen 6.1d** | **Fragments.** UNA/UNB/UNZ examples (ch. 5) and DTM/UNB time-zone examples (ch. 3). | Release-independent | as 1 | Local only. Best source for the time and envelope rules. | verified |
| 4 | **hupe1980/mako**, `crates/edi-energy/tests/fixtures/` | **Yes.** Complete, synthetic interchanges in `valid/` and `invalid/` folders, with `.expected.json`. | UTILMD S2.2 (Strom 55xxx, Gas 44xxx), MSCONS 2.5 and 2.4c, APERAK 2.2, CONTRL 2.0b, COMDIS, IFTSTA | **MIT OR Apache-2.0** | **Copy** with attribution | verified |
| 5 | **conuti-gmbh/maco-edi-testfiles** | **Yes, the broadest set.** 5,092 files: an `.edi` inbound file and a BO4E `.json` outbound file per test case, for 17 message types. | v202404, v202510, v202604, **v202610** (UTILMD S2.2, MSCONS 2.5, APERAK 2.2 with one file per error code) | **None.** No LICENSE file and no README. | **Reference only** (all rights reserved by default) | verified |
| 6 | **Hochfrequenz/TransformerBeeClient.py**, `integrationtests/TestEdifact/FV2310/55001.edi` | Yes, one message | UTILMD S1.1 (old release) | MIT | Copy (as a legacy-version fixture) | verified |
| 7 | **Hochfrequenz/EDILibrary**, `EDILibraryTests/*.cs` | Fragments inside C# test strings | UTILMD 5.2b, S1.1, S1.1a, G1.0a (old); plus a fake "MSCONS:D:1" MIG | MIT | Copy (version-header edge cases only) | verified |
| 8 | Other GitHub MSCONS repos (vdmitriyev/msconsconverter, derrickoswald/MSCONS, jay-christnach/mscons-parser, sapstern/edifactconverter, energychain/edifact-to-json-transformer) | Yes, but old or not German MaKo | MSCONS 2.2e (2016), Swiss D:99A, Luxembourg 1.0c, UTILMD 5.1f (2017), generator with a non-existent "MSCONS:D:11A:UN:2.6" | MIT / MIT / GPL-3.0 / Apache-2.0 / MIT | Not recommended (outdated or off-standard) | verified |
| 9 | Hochfrequenz kohlrahbi, BO4E-python, machine-readable_message-implementation-guide, ahb-tabellen, edifact-generator, mig_ahb_utility_stack | **No.** 0 `.edi` files in each tree. | n/a | various | n/a | verified |
| 10 | UNECE UN/EDIFACT directories D.11A / D.04B / D.07B | Segment and code definitions, no MaKo messages | UNTDID | **not verified** (every UNECE URL returned HTTP 403) | Probably a reference for the segment dictionary | **unverified** |

**Key finding for the tool spec: DTM format code 203 does not occur in the current release.** The UTILMD MIG S2.2, MSCONS MIG 2.5, APERAK MIG 2.2, AF 6.1d **and** the three AHBs (UTILMD Strom 2.2, MSCONS 3.2, APERAK 1.1) contain **0** occurrences of `:203` or `203 CCYY…`. The examples in the current MIGs use these DE2379 codes:

| Document | Codes used in its `Beispiel` lines (count) |
|---|---|
| UTILMD MIG S2.2 | 303 (31), Z01 (8), 106 (3), 104 (2), 102, 602, 610, 802 |
| MSCONS MIG 2.5 | 303 (8), 610 (3), 102 (2), 304 (2) |
| APERAK MIG 2.2 | 303 (2) |

AF 6.1d §3.1 requires 303 for every point in time, with UTC offset `+00` only (quoted in section 3). Format 203 (`CCYYMMDDHHMM`, no zone) appears only in old community samples: EDILibrary tests (UTILMD 5.2b, 2021), msconsconverter (MSCONS 2.2e, 2016) and sapstern (UTILMD 5.1f, 2017).

---

## 1. EDI@Energy documents (bdew-mako.de)

**Download.** The `GET https://www.bdew-mako.de/api/documents` index was filtered for UTILMD/MSCONS/APERAK/CONTRL with `isFree:true`, `fileType` PDF and `validTo` null. The files came from `GET https://www.bdew-mako.de/api/downloadFile/{fileId}` and were stored in the session scratchpad (`…/scratchpad/edifact-samples/pdfs/`), not in the repo.

| fileId | Document | Pages |
|---|---|---|
| 12305 | UTILMD MIG Strom S2.2, consolidated reading version, Stand 06.08.2026 | 536 |
| 12279 | UTILMD AHB Strom 2.2, consolidated reading version, Stand 29.06.2026 | 944 |
| 12175 | MSCONS MIG 2.5 | 51 |
| 12172 | MSCONS AHB 3.2 | 156 |
| 12154 | APERAK MIG 2.2 | 27 |
| 12147 | APERAK AHB 1.1 | 55 |
| 12005 | CONTRL MIG 2.0b, extraordinary publication 11.12.2025 | 17 |
| 12145 | Allgemeine Festlegungen 6.1d | 118 |
| 12323 | BDEW-Anwendungshilfe Einführungsszenario UTILMD 01.10.2026, v1.2 | 26 |

Method: `pdftotext -layout`, then a grep for `Beispiel`, `Nachrichtenbeispiel`, `Beispielnachricht`, `Anhang`, and lines that look like EDIFACT (`XXX+…'`). **None of the UTILMD/MSCONS/APERAK/CONTRL documents has a "Nachrichtenbeispiel" chapter or an appendix with a complete interchange.**

A title search over the whole bdew-mako.de index (`beispiel|muster|test|schulung|leitfaden|example|sample`) found exactly one document family: **"EDI@Energy Anwendungshilfe Beispiele von Berechnungsformeln für das Solarpaket 1"** (v1.0, fileIds 9099/9140, superseded; **v1.1, fileId 11113**, `validFrom 2024-04-03`, `validTo null`, 20 pages). It contains **four complete UNH…UNT messages**, but of type **UTILTS** (`UNH+1+UTILTS:D:18A:UN:1.1c'` … `UNT+40+1'`; others with `UNT+40`, `UNT+96`, `UNT+12`), with no UNB/UNZ. That is out of scope for UTILMD/MSCONS/APERAK, and the UTILTS version is old. Still, it is the only complete BDEW-published message example I found. It is local-only, like all bdew-mako.de documents.

### 1a MIGs: one example per segment (partial)
Every segment page in a MIG ends with a `Beispiel:` line that shows that single segment, sometimes with a short explanation. The examples are **isolated**: their values are not consistent with each other. For example, the MSCONS MIG's `UNT+38+1'` does not count the segments shown, and the dates in the UTILMD MIG examples run from 1999 to 2025. Stitching them together would therefore **not** give a structurally valid message **(interpretation)**.

| MIG | Example pages | Segment examples | Coverage |
|---|---|---|---|
| UTILMD S2.2 | p. 26–533 | ~501 | every segment and qualifier variant: UNH, BGM, DTM, NAD, IDE, STS, LOC, RFF, SEQ, CCI, CAV, FTX, AGR, … |
| MSCONS 2.5 | p. 6–50 | 42 | UNB → UNZ in order, including LIN/PIA/QTY/STS |
| APERAK 2.2 | p. 5–26 | ~20 | UNH, BGM, DTM, RFF, NAD, ERC, FTX, UNT |
| CONTRL 2.0b | p. 5–16 | 6 | UNH, UCI, UCM, UCS, UCD, UNT |

Short excerpts:
- MSCONS MIG 2.5, p. 6–7 and p. 50 (envelope, plus UNH with the split-message reference S010):
  ```
  UNB+UNOC:3+4012345678901:14+4012345678901:14+200426:1151+ABC4711++TL++++1'
  UNH+1+MSCONS:D:04B:UN:2.5+UNB_DE0020_nr_1+1:C'
  UNH+4+MSCONS:D:04B:UN:2.5'
  UNZ+1+ABC4711'
  ```
  The MIG explains that the first three UNH variants are "Beispiele zur marktlokationsscharfen Allokationsliste Gas, die auf 3 Nachrichten aufgeteilt wurde", and that `UNH+4…` is the case "wenn keine Aufteilung der Nachricht erfolgt".
- UTILMD MIG S2.2, p. 26 ff.:
  ```
  UNH+1+UTILMD:D:11A:UN:S2.2+UNB_DE0020_nr_1+1:C'
  BGM+E01+MKIDI5422'
  DTM+137:199904081315?+00:303'
  ```
- APERAK MIG 2.2, p. 5 ff.:
  ```
  UNH+1+APERAK:D:07B:UN:2.2'
  ERC+Z10'
  FTX+ABO+++DE00056266802AO6G56M11SN51G21M24S:201204181115?+00?:303'
  UNT+20+1'
  ```
  The FTX example comes with this explanation: *"In diesem Beispiel wird dargestellt, dass der Messlokation mit der Messlokations-ID DE00056266802AO6G56M11SN51G21M24S zum Zeitpunkt 18.04.2012 13:15 Uhr gesetzlicher deutscher Zeit, der Absender nicht zugeordnet ist."* It shows release-character escaping (`?+`, `?:`) inside FTX, which makes a good parser test case.
- CONTRL MIG 2.0b, p. 5: `UNH+hji78+CONTRL:D:3:UN:2.0b'` … `UNT+6+hji78'`

### 1b AHBs: only fragments
- **APERAK AHB 1.1, §2.1.2.3 "Beispiele für die Ortsangabe des AHB-Fehlers"** (p. 12–13). The erroneous segment `DTM+137::303` produces the FTX location reference `FTX+Z02+++ Dokumentendatum: DTM?+137?:?:303`. Chapter 4.3 (p. 34 ff.) is the error-code table Z10–Z44 and contains no EDIFACT examples.
- **MSCONS AHB 3.2, p. 8:** DTM+163/164 examples around the clock changes (Stromtag vs. Gastag), e.g. `DTM+163:202010242200?+00:303'` = "von 24.10.2020 entspricht: 25.10.2020". These are useful test vectors for the DST handling of a 303 interpreter.
- **UTILMD AHB Strom 2.2, p. 55–57:** a SEQ/RFF fragment for the *Lokationsbündelstruktur* of a "Musterhaus", e.g. `SEQ+Z78'`, `RFF+Z31:9992000000133:1'`. §5.5.3 "Beispiel" (p. 47–48) is a drawing and a table, not EDIFACT.
- **BDEW-Anwendungshilfe Einführungsszenario UTILMD 1.2 (fileId 12323):** mentions segments in prose (`CCI+Z69`, `CCI+Z63 … CAV+ZH7`) but has no messages.

### 1c Allgemeine Festlegungen 6.1d: envelope and time examples
- Chapter 5 "Service-Segmente" (p. 49–52):
  ```
  UNA:+.? '
  UNB+UNOC:3+4012345678901:14+4012345678901:14+211224:1815+ABC0815++EM++++1'
  UNZ+1+ABC0815'
  ```
  On UNA (p. 48–49): *"Bei Anwendung der Standardtrennzeichen braucht das UNA-Segment nicht gesendet werden. Wenn es gesendet wird, muss es unmittelbar dem UNB-Segment vorangehen und die sechs vom Absender gewählten Trennzeichen enthalten."* The parser therefore has to accept interchanges **with or without** UNA.
- Chapter 3 "Zeitangaben und Zeitzonen" (p. 28–46) contains worked examples that map statutory German time to UTC for UNB and DTM, e.g. (p. 30) *"Nachrichtendatum: DTM+137:202103011212?+00:303' (01.03.2021 12:12 Uhr UTC)"*, and (p. 31) the UNB with `210301:1212`. The UNB timestamp is S004 `YYMMDD:HHMM` in UTC; it is not a DTM segment.
- §3.1 (p. 28–29), quoted verbatim: *"In der EDIFACT Nachricht wird im DTM-Segment der Qualifier 303 CCYYMMDDHHMMZZZ in DE2379 für alle Zeitangaben verwendet, wenn: es sich bei der Angabe um einen Zeitpunkt handelt oder … ein Zeitintervall …, welches mit zwei DTM-Segmenten übermittelt wird. Wird der Qualifier 303 … verwendet, so ist an der Stelle, an der im DE2380 die Abweichung zur UTC (ZZZ3) angegeben wird, ausschließlich der Wert „+00" erlaubt."* For *spartenspezifische prozessuale Zeitangaben*, only certain HHMM values are allowed (Strom 2200/2300, Gas 0400/0500), and §3.3–3.5 give examples. One example, `DTM+92:202210302300?+00:303'`, is explicitly marked as not allowed: *"Der Wert „2300" ist damit … nicht zulässig."* That makes it a ready-made negative test idea.
- §3.9: format 304 (`CCYYMMDDHHMMSSZZZ`) allows a leap second.

### 1d Licence context
See [2026-10-13-1254-mako-facts-and-licences.md §1b](2026-10-13-1254-mako-facts-and-licences.md): there is no licence, and `bdew-mako.de/legal` forbids copying, distribution and *"in eigenen Produkten verwendet werden"* without permission. **(interpretation)** The short segment quotations above, with their source, are kept to a minimum on purpose. The PDFs and their full example lists must not be committed or turned into fixtures.

---

## 2. Open-source repositories

Search method: GitHub repository search (`UTILMD edifact`, `MSCONS`, `APERAK edifact`, `edifact energy germany`), GitHub code search for the exact headers `"UTILMD:D:11A:UN"` (1,856 hits), `"MSCONS:D:04B:UN"` (260 hits) and `"APERAK:D:07B:UN"` (137 hits), and a listing of all Hochfrequenz org repos. I reviewed only the first ~60 hits per code-search query.

### 2a hupe1980/mako (best candidate to copy)
- URL: https://github.com/hupe1980/mako (Rust workspace "for end-to-end German energy market communication"; created 2026-06-01, last push 2026-10-10)
- Licence: **MIT OR Apache-2.0**. README: *"Licensed under either of MIT or Apache 2.0, at your option."* `LICENSE-MIT`: *"Copyright (c) 2026 Frank Hübner"*. The GitHub API reports Apache-2.0.
- Paths: `crates/edi-energy/tests/fixtures/<type>/{valid,invalid}/*.edi`, with an `.expected.json` per invalid case (e.g. `{"expected_rule_prefixes": ["SEM-MSCONS-PERIOD-ORDER"]}`). Also `demos/nb-stp/fixtures/utilmd-55001.edi`.
- Coverage:
  - UTILMD S2.2 Strom: 55001, 55002, 55036, 55039–55044, 55051–55053, 55168–55170.
  - UTILMD Gas: 44001, 44022–44024, 44039–44044, 44051–44053, 44168–44170, 44183, plus pid_441xx variants.
  - MSCONS: 13002 Gas in 2.5 and 2.4c.
  - APERAK 2.2: 29001 Verarbeitbarkeitsfehler (ERC+Z10) and 29002 Anerkennungsmeldung.
  - CONTRL 2.0b: accepted and rejected.
  - COMDIS, IFTSTA.
  - Invalid cases: e.g. `mscons/invalid/inverted_period.edi`, `missing_sts_z32.edi`, `bad_melo.edi`; `utilmd/invalid/55240_falsches_bgm.edi`, `bad_lokations_id.edi`; `aperak/invalid/missing_acw_ref.edi`; `contrl/invalid/missing_uci.edi`.
- Synthetic? **Yes, by its own statement.** The fixtures README says: *"A fixture here is either an example a reader can copy — a Beispielnachricht with synthetic MP-IDs, Lokations-IDs and dates — or a defect that must be refused."* It also states a convention: *"`99…` is `500`/`293` (BDEW), `98…` is `502`/`332` (DVGW), a GLN is `14`/`9`"*, and *"The `UNB` parties must be the message's `NAD+MS`/`NAD+MR` (Allgemeine Festlegungen § 2.13)"*.
- Checked by script: UNH..UNT counts match the declared UNT (UTILMD 55001: 23, MSCONS 13002 Gas 2.5: 14, APERAK 29001: 12, CONTRL rejected: 3, MSCONS inverted_period: 17), and the UNZ references match the UNB references. **No UNA segment** in these files; standard separators are implied.
- Copyable? **Yes.** Both licences allow copying into a public repo. Keep the copyright notice (MIT) or add a NOTICE/attribution (Apache-2.0). **(interpretation)** I did not check whether any rights holder (BDEW) could claim rights over AHB-derived structures; see Open points.
- Excerpt (`utilmd/valid/beispiel_55001_lieferbeginn.edi`, first segments):
  ```
  UNB+UNOC:3+9907317000007:500+4012345000023:14+261001:0700+00001'
  UNH+00001+UTILMD:D:11A:UN:S2.2'
  BGM+E01+00055001'
  DTM+137:202610010000?+00:303'
  NAD+MS+9907317000007::293'
  ```
  Excerpt (`aperak/valid/beispiel_29001_verarbeitbarkeitsfehler.edi`): `UNH+00001+APERAK:D:07B:UN:2.2'` … `ERC+Z10'` `FTX+ABO+++Prüfidentifikator ungültig'` … `UNT+12+00001'` `UNZ+1+00004'`. The UNB recipient `9907317000007:500` and `NAD+MR+9907317000007::293` follow the repo's stated 99… = 500/293 pairing.

### 2b conuti-gmbh/maco-edi-testfiles (broadest, but unlicensed)
- URL: https://github.com/conuti-gmbh/maco-edi-testfiles (created 2024-06-10, last push 2026-10-02, 2 stars)
- Licence: **none**. The GitHub API returns `license: null`, `/readme` returns 404, and the root holds only `.gitignore`, `inbound/` and `outbound/`. **(interpretation)** Without a licence the default is all rights reserved, so the files can be **referenced only, not copied**. Asking conuti for a licence (e.g. via a GitHub issue) is possible.
- Structure: 5,092 files. `inbound/v<release>/<type>/<Prüfidentifikator>/<n>.edi` holds the EDIFACT; `outbound/…/<n>.json` holds the matching BO4E JSON (e.g. `"code": "ID_UNBEKANNT"` for Z10). Releases: v202404 (upper-case folder names), v202504 (outbound only), v202510, v202604, **v202610**.
- v202610 inbound counts: utilmd 178, utilmdGas 9, mscons 26, aperak 20 (`99999/Z10.edi … Z44.edi` plus `Anerkennungsmeldung.edi`), orders 28, ordrsp 34, insrpt 18, partin 14, quotes 12, and others.
- Latest commit message (2026-08-19): *"Ergänzung 202610, Update 202604 — Abgleich gegen maco-templater-app … v202610: neu aufgenommen mit 372 Testfall-Paaren zu 258 Prüfidentifikatoren in 17 Nachrichtentypen"*. So these appear to be generated from conuti's own template tool.
- Synthetic? **Probably synthetic.** The data comes from a template tool, the IDs are of the "9980000000001" type and the references are random strings. Some files contain real-looking public codes, e.g. the EIC `11XEONBAYERN---I` and MP-IDs such as `9900321000005`, so I cannot rule out that they come from real market partners. Not verified.
- **They are templates, not ready-to-parse files:** the UNB contains placeholders, e.g. `+{{date}}:{{time}}+`. These must be substituted before parsing.
- Checked by script: UNT counts match (APERAK Z10: 12, MSCONS 13002/1: 35, UTILMD 55001/1: 39).
- Excerpt (`inbound/v202610/aperak/99999/Z10.edi`, a few segments only):
  ```
  UNA:+.? '
  UNH+DDBEDKCEEGFIEF+APERAK:D:07B:UN:2.2'
  ERC+Z10'
  UNT+12+DDBEDKCEEGFIEF'
  ```
- Use: cross-check which APERAK codes and Prüfidentifikatoren exist in v202610, and compare the segment order when writing our own synthetic messages.

### 2c Hochfrequenz/TransformerBeeClient.py
- URL: https://github.com/Hochfrequenz/TransformerBeeClient.py. Licence **MIT** (*"Copyright (c) 2024 Hochfrequenz Unternehmensberatung GmbH"*).
- Path: `integrationtests/TestEdifact/FV2310/55001.edi` (plus the `.json` BO4E result).
- Version: `UNH+11223344556678+UTILMD:D:11A:UN:S1.1'`, the format release of 01.10.2023, which is **outdated**.
- Synthetic: the MP-IDs `9912345789012` and `9909876543210` are clearly made up. It contains a fictitious person (`NAD+Z05+++Schaefer:Ulrike:::Frau:Z01+Flughafenstrasse::64+Vilseck++92247 +DE'`).
- Notable edge case: **`UNA:+,? '`**, i.e. a comma as decimal mark, which is a good parser test. UNT count: 31 = declared (checked).
- Copyable: yes (MIT), as a "legacy version / non-default UNA" fixture.

### 2d Hochfrequenz/EDILibrary
- URL: https://github.com/Hochfrequenz/EDILibrary. Licence **MIT**.
- `EDILibraryTests/EDIHelperTests.cs` holds inline strings with headers `UTILMD:D:11A:UN:5.2b`, `S1.1`, `S1.1a`, `G1.0a`, used for format-version detection, plus DTM `:203` and a GLN-less UNB (`123456789012345:500`). These are fragments, not complete interchanges (no UNT/UNZ).
- `EDILibraryTests/SyntheticEdifactFixture.cs` says explicitly: *"entirely synthetic … do not reproduce any real Hochfrequenz Message Implementation Guide. 'MSCONS' is used as the UNH message type identifier only …"*. It is **not** usable as an MSCONS sample.
- Use: optional, for test cases on version-string parsing (`5.2b` vs `S1.1a` vs `G1.0a`).

### 2e Other repositories (checked, not recommended)
| Repo | Licence | Content | Why not |
|---|---|---|---|
| https://github.com/vdmitriyev/msconsconverter (`tests/data/MSCONS_TL_SAMPLE01.txt` …) | MIT | MSCONS **2.2e**, 2016, `DTM:203`, `?+01` offsets, `UNA:+,? '` | outdated release; IDs synthetic (`1234567889111`) |
| https://github.com/derrickoswald/MSCONS (`data/*.txt`) | MIT | MSCONS **D:99A 1.6**, Swiss EIC `12X-…`, `CH…` metering points | Swiss standard; file names look like real exports |
| https://github.com/jay-christnach/mscons-parser (`TL-example.mscons.txt`) | GPL-3.0 | MSCONS 1.0c, Luxembourg EIC `20XV-ESCH-AL---R` | not German; copyleft |
| https://github.com/sapstern/edifactconverter (`openedifact-sample-01/src/main/resources/UTILMD*.edi`) | Apache-2.0 | UTILMD **5.1f** (2017), `DTM+137:…:203`, real-looking contact data (a Stadtwerke team mailbox and phone number; not reproduced here) | outdated; looks like an anonymised-real or real message, so do not reuse |
| https://github.com/energychain/edifact-to-json-transformer (`src/utils/testDataGenerator.js`) | MIT | JS generator, emits `UTILMD:D:11A:UN:2.6` and **`MSCONS:D:11A:UN:2.6`** | wrong directory and version (MSCONS is D.04B); not authoritative |
| Hochfrequenz kohlrahbi (GPL-3.0), BO4E-python (MIT), machine-readable_message-implementation-guide (no licence), ahb-tabellen (no licence) | — | AHB/MIG scrapers and data | **0 `.edi` files** in each tree |
| Hochfrequenz/edifact-generator (no licence; README only), mig_ahb_utility_stack (MIT, archived) | — | — | no sample messages |
| `edi_energy_scraper` | — | `Hochfrequenz/edi_energy_scraper` returns 404 (renamed or private); only a fork `wbarnha/edi_energy_scraper` (MIT) was found | a document scraper, not samples (not inspected further) |

---

## 3. Other public sources
- **BDEW/EDI@Energy training material:** the bdew-mako.de document index contains no example, training or "Muster" documents (title search). I did not search training material outside bdew-mako.de (e.g. BDEW-Akademie); it is normally paid. **Unverified.**
- **Allgemeine Festlegungen 6.1d:** see 1c. It is the best primary source for the envelope (UNA/UNB/UNZ), separator and time rules that `explain_edifact` checks.
- **UN/EDIFACT directories (UNECE UNTDID):** I tried the expected URLs `https://service.unece.org/trade/untdid/d11a/trmd/utilmd_c.htm`, `…/d04b/trmd/mscons_c.htm`, `…/d07b/trmd/aperak_c.htm`, `…/d11a/tred/tred2379.htm`, `https://unece.org/trade/uncefact/unedifact/download` and `https://unece.org/legal-notice`. **All returned HTTP 403** from this environment, both with curl (default and browser user agent) and with WebFetch. So neither the content nor the terms of use were verified. A web search did not surface the official page either. Fallback: the MIGs already describe the BDEW subset of every segment and data element, including the code lists for DE2379 (102, 104, 106, 303, 304, 602, 610, 802, Z01). Those are the binding definitions for MaKo anyway, but they are local-only. The segment *names* and the ISO 9735 service-segment structure are generic facts and can be written into our own dictionary in our own words **(interpretation)**.

---

## Recommendation for the project

1. **Positive unit-test fixtures (copy, with attribution):** copy 3–5 files from hupe1980/mako into `tests/fixtures/edifact/`. Copy `LICENSE-MIT` verbatim next to them (MIT requires the copyright and permission notice to go with the copies), or put it into a `THIRD_PARTY_LICENSES` file, and add an attribution line ("from github.com/hupe1980/mako, MIT OR Apache-2.0, © 2026 Frank Hübner"):
   - `utilmd/valid/beispiel_55001_lieferbeginn.edi` (UTILMD S2.2)
   - `mscons/valid/beispiel_13002_gas_release_2_5.edi` (MSCONS 2.5)
   - `aperak/valid/beispiel_29001_verarbeitbarkeitsfehler.edi` (APERAK 2.2, ERC+Z10)
   - `contrl/valid/rejected.edi` (CONTRL 2.0b; optional)
   - one `invalid/` file with its `.expected.json` (e.g. `mscons/invalid/inverted_period.edi`) as a semantic negative

   Optionally add TransformerBeeClient.py's `55001.edi` (MIT) as a **legacy S1.1 + `UNA:+,? '`** fixture.
2. **Negative structural fixtures (write synthetically by mutating the positives).** All of these are trivial and licence-free:
   - wrong UNT count;
   - UNH/UNT reference mismatch;
   - UNB/UNZ reference mismatch, and a wrong UNZ message count;
   - `303` without `?+00`, or with `?+01`;
   - legacy `:203`;
   - an unknown DE2379 code;
   - UNA present vs. absent;
   - a non-default UNA (comma decimal);
   - an escaped `?'` inside FTX;
   - a truncated message (no UNT/UNZ);
   - multiple UNH/UNT pairs in one UNB.
3. **APERAK error-code coverage:** generate Z10…Z44 variants ourselves by swapping `ERC+Zxx` in the mako APERAK fixture. Take the list of valid codes from APERAK AHB 1.1 ch. 4.3 (see the facts file §7). Use conuti's v202610 `aperak/99999/` only as a **reference** to cross-check which codes have test cases (Z10, Z14–Z21, Z24–Z27, Z30, Z33, Z34, Z42–Z44).
4. **Demo messages:** write our own synthetic UTILMD 55001 (Anmeldung), MSCONS (e.g. 13002 or a 15-minute load profile) and APERAK Z10/Z29 with obviously fake IDs: `99…` MP-IDs with valid check digits (our ID validator can generate them), MaLo IDs with a valid Lok/Waggon check digit, and a 33-character `DE0000…` MeLo. Follow the segment order seen in the MIGs and in mako. Do **not** show BDEW MIG example values verbatim in the UI.
5. **Tool-spec correction:** the DTM check should treat **303 (with `+00`) as the norm**, accept 102, 104, 106, 304, 602, 610, 802 and Z01 where the MIG allows them, and flag **203 as "legacy / not in the current release"** rather than as valid. UNB date and time (S004 `YYMMDD:HHMM`) is a separate check.
6. **Segment dictionary:** write the labels ourselves (German/English names, short descriptions) based on our reading of the MIGs. Do not copy MIG tables. Keep the PDFs in the local KB only.

---

## Open points (not verified)
1. **UNECE directory access and terms:** every UNECE URL returned 403. Retry from another network, and check the UNECE legal notice before relying on it as an open segment dictionary.
2. **conuti licence:** the repo has no LICENSE. We could ask conuti (GitHub issue) whether a permissive licence is intended. Until then, reference only.
3. **Real or synthetic in conuti:** some MP-IDs and EICs look real (e.g. `11XEONBAYERN---I`, `9900321000005`). Not verified against the BDEW code directory.
4. **Rights in AHB-derived fixtures:** whether synthetic messages that follow the BDEW MIG/AHB structure (mako, our own) carry any BDEW rights is a legal question, not answerable here. **(interpretation)** It is unlikely to be an issue for synthetic values in a standard syntax.
5. **Code-search coverage:** GitHub code search showed only the first ~60 of 1,856 (UTILMD), 260 (MSCONS) and 137 (APERAK) hits. More repos with fixtures may exist (e.g. in C# or Java). Not reviewed: `schleupen/as4-connect-business-api-adapter` (test fixture with an MSCONS header), `noobymatze/edifact-rs` (MIT, MaKo-subset parser), `h2nguyen/EDIParse`, `architeacher/edifact-parser`.
6. **The mako fixtures were not validated against the AHB** beyond the structural checks above (UNT counts, UNB/UNZ references). The repo claims conformance via its own test suite, which I did not run.
7. **BDEW training material** outside bdew-mako.de (BDEW-Akademie, EDI@Energy workshops) was not searched.
