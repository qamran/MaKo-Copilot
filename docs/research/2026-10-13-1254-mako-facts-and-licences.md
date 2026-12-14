# MaKo facts and licences: research notes (2026-10-13)

Primary-source research for the MaKo Copilot (RAG + tool-calling chatbot for MaKo clerks at MSB/VNB).
All facts below were read directly from the source on 2026-10-13. When a statement is my interpretation rather than the source's wording, it is marked **(interpretation)**. None of this is legal advice.

Abbreviations used by the sources: ÜT = *Tag des Empfangs der Übertragungsdatei* (the day the transfer file is received), ÜZ = *Zeitpunkt des Empfangs* (the date and time it is received), WT = Werktag (working day), T = Tag (calendar day), LFN/LFA = new/old supplier, NB = network operator, MSBN = new metering point operator.

---

## Summary

| # | Question | Verified answer | Confidence | Main source |
|---|---|---|---|---|
| 1a | Where are EDI@Energy docs published? | **bdew-mako.de** (the "BDEW MaKo-Plattform", run by Energie Codes und Services GmbH for BDEW). It replaced edi-energy.de in Nov 2024, and edi-energy.de now 301-redirects to `bdew-mako.de/edi-energy`. BNetzA also publishes the PDFs as annexes to its data-format notices (*Mitteilungen*). | verified | https://www.bdew-mako.de/edi-energy, https://www.bundesnetzagentur.de/DE/Beschlusskammern/BK06/BK6_83_Zug_Mess/835_mitteilungen_datenformate/Datenformate-node.html |
| 1b | Licence and terms of use | **No explicit licence.** PDFs and DOCX files are free to download without a login. The site's "Rechtliches" page states that all works are protected by copyright and must not be copied, reproduced, changed, distributed, made publicly available, **or used in own products** without terms of use or prior express permission. No such terms of use exist for the free PDFs. Whether a private, non-redistributed local RAG index is allowed **cannot be answered from the sources**. | terms: verified; "private RAG OK?": **unverified** | bdew-mako.de `/legal` (Stand März 2025) |
| 1c | Current format release and the next one | Current: the set valid **from 01.10.2026** (BNetzA Mitteilung Nr. 56), e.g. UTILMD AHB Strom 2.2 / MIG S2.2, MSCONS AHB 3.2 / MIG 2.5, APERAK AHB 1.1 / MIG 2.2, CONTRL AHB 1.0 / MIG 2.0b, Allgemeine Festlegungen 6.1d, Prüfi-Übersicht 4.0, EBD 4.3. Next: **01.04.2027** (Mitteilung Nr. 58), which brings **no new EDIFACT or API documents**; only *Regelungen zum Übertragungsweg* 1.11 and Redispatch ActivationDocument AWT 1.1g change. "FV2510"/"FV2610" are **industry shorthand, not official names**. | verified (names: verified as *not* official) | BNetzA Mitteilungen 56 and 58; bdew-mako.de API |
| 1d | PDF only, or also machine-readable? | PDF is the only binding format. A DOCX (or XLSX for the Prüfi overview) "informatorische Lesefassung" is free. **XML versions of MIG/AHB cost money** (annual subscription; `isFree:false` in the API). Redispatch XSDs are free. API-Webdienste are published as OpenAPI on GitHub. A JSON document index is openly available at `bdew-mako.de/api/documents`. | verified | bdew-mako.de API + `/order` page; APERAK AHB 1.1 disclaimer |
| 2 | BDEW Anwendungshilfen | Some are public on bdew.de, e.g. "Identifikatoren in der Marktkommunikation" v1.2. Others are only in the members' area ("BDEW plus"). **No open licence**: the bdew.de imprint says the content is copyrighted and any use beyond legal exceptions needs consent. | verified | https://www.bdew.de/service/anwendungshilfen/, https://www.bdew.de/impressum/ |
| 3 | Current GPKE / WiM / MaBiS | All three are currently valid per **BK6-24-174** (decision of 24.10.2024), **valid since 06.06.2025**. GPKE Teil 4 is still per **BK6-22-024** (21.03.2024). The documents are public PDFs. Reuse: §5(1) UrhG makes "Entscheidungen" and "amtliche Erlasse" copyright-free, but the BNetzA imprint claims copyright and licenses site content as **CC BY-ND 4.0 DE** unless marked otherwise. | case numbers: verified; reuse status: partially verified | BNetzA GPKE/WiM/MaBiS pages; gesetze-im-internet.de/urhg/__5.html; BNetzA Impressum |
| 4 | LFW24 start date and deadlines | Start: **06.06.2025**, not 04.04.2025 (postponed by BK6-22-024 Mitteilung Nr. 4 of 06.12.2024 and data-format Mitteilung Nr. 47). WT = not a Saturday, Sunday or public holiday. **A holiday in any one Bundesland counts nationwide.** **24.12 and 31.12 count as holidays.** Registration (*Anmeldung*) and deregistration (*Abmeldung*): latest ÜT is "the day before the last WT before" the assignment start or end date. NB answers on the 1st WT after the ÜT, by 07:00 / 09:00 / 11:00 / 12:00 depending on the step. | verified | BK6-24-174 GPKE Teil 1 §7 and Teil 2 |
| 5a | MaLo-ID | **11 digits.** Position 1 is 1–9 (4–9 = BDEW, 1–3 = DVGW). Positions 2–10 are 0–9. Position 11 is the check digit, computed with the "Lok- und Waggon-Kennzeichnungsverfahren": sum(odd positions) + 2·sum(even positions), then the distance to the next multiple of 10 (10 becomes 0). Worked example: 4137355924 → 1. **Not Luhn.** | verified | BDEW AWH "Identifikatoren in der Marktkommunikation" v1.2 (07.02.2025) |
| 5b | MeLo-ID (Zählpunktbezeichnung) | A **33-character** string (EBD 4.3). Formed according to **VDE-AR-N 4400 (MeteringCode) / FNN Anwendungsregel**, a paid VDE standard. Its internal structure ("DE" + …) and whether it has a check digit are **not verified** here. | partially verified | EBD 4.3; Allgemeine Festlegungen 6.1d §2.19 |
| 5c | NeLo, NeBe, TR/SR/SG/CR, Paket-ID | 11 alphanumeric characters. Prefix: E = NeLo, F = NeBe, A = CR, B = SG, C = SR, D = TR, P(+9) = Paket. Check digit uses the "ASCII-Verfahren" (letters are converted to their ASCII value). Issued by Energie Codes und Services GmbH. | verified | BDEW AWH Identifikatoren v1.2 |
| 6 | MsbG | https://www.gesetze-im-internet.de/messbg/ (note: the path is `messbg`, not `msbg`). Available as HTML, PDF, XML and EPUB. Status: last amended by Art. 17 G v. 18.12.2025. §5(1) UrhG: laws are not protected by copyright. | verified | gesetze-im-internet.de |
| 7 | APERAK error codes and Prüfidentifikatoren | Error codes (Z10 … Z44) are defined in the **APERAK AHB 1.1, chapter 4.3** "Fehlercodes in ERC-Segment" (DE9321). Prüfidentifikatoren (5-digit, e.g. 55001 = Anmeldung verb. MaLo) are listed in the "Anwendungsübersicht der Prüfidentifikatoren" 4.0 and the per-message AHBs. The EBD answer codes (A01 … and E_xxxx diagram IDs) are in "Entscheidungsbaum-Diagramme und Codelisten" 4.3. All are free PDFs. | verified | bdew-mako.de documents (fileIds 12147, 12308, 12242) |

---

## 1. EDI@Energy documents

### 1a Where they are published
- **bdew-mako.de** is the official platform. Its "Über uns" page says: *"Entwickler und Betreiber der Plattform ist die Energie Codes und Services GmbH im Auftrag des BDEW … Im November 2024 gelauncht, hat die BDEW MaKo-Plattform die Internetseite www.edi-energy.de abgelöst."* (source: the `AboutView` page of https://www.bdew-mako.de/about)
- `https://www.edi-energy.de/` returns `301` to `https://www.bdew-mako.de/edi-energy`. That page says: *"www.edi-energy.de wird abgeschaltet. Alle Services und Dokumente finden Sie jetzt unter www.bdew-mako.de."*
- BNetzA's data-format page names bdew-mako.de as the overview: *"Eine Übersicht der EDI@Energy-Dokumente … finden Sie im Forum Datenformate des BDEW (www.bdew-mako.de)"*. Each Mitteilung also attaches the PDFs, e.g. Mitteilung Nr. 56 lists Allgemeine Festlegungen 6.1d, APERAK AHB 1.1, UTILMD AHB Strom 2.2, … as BNetzA-hosted PDFs. https://www.bundesnetzagentur.de/DE/Beschlusskammern/BK06/BK6_83_Zug_Mess/835_mitteilungen_datenformate/Datenformate-node.html
- **Machine-readable index:** the site is a JS single-page app, but its backend API is publicly reachable without login:
  - `GET https://www.bdew-mako.de/api/documents` returns JSON (1,589 entries on 2026-10-13) with `title`, `fileId`, `validFrom`, `validTo`, `fileType`, `isFree`, `link`.
  - `GET https://www.bdew-mako.de/api/downloadFile/{fileId}` downloads the file. For example, fileId 12147 is APERAK AHB 1.1 and 12145 is Allgemeine Festlegungen 6.1d.

### 1b Terms of use, copyright and licence
The page `https://www.bdew-mako.de/legal` ("Rechtliches", *Stand: März 2025*), section 3 "Urheber- und Kennzeichenrecht", says (quoted verbatim):
> "Sämtliche Seiteninhalte und Werke auf dieser Internetseite unterliegen dem deutschen Urheberrecht und dürfen außerhalb dessen Grenzen nur mit ausdrücklicher Zustimmung der Energie Codes und Services GmbH oder ggf. des Rechteinhabers vervielfältigt, bearbeitet, verbreitet oder auf andere Weise verwertet werden. Die Produkte auf diesen Seiten dürfen nur entsprechend den jeweiligen Nutzungsbedingungen verwendet werden. Ohne Nutzungsbedingungen oder ausdrückliche vorherige Genehmigung der Energie Codes und Services GmbH dürfen die Produkte dieser Internetseite weder ganz noch teilweise kopiert, vervielfältigt, verändert, verbreitet oder öffentlich zugänglich gemacht **oder in eigenen Produkten verwendet werden**."

Section 1 calls them *"die kostenfrei bereitgestellten Dokumente"* and disclaims liability. Paid XML files have a separate liability clause.

What I checked:
- I found **no explicit licence text** (no CC, no "Nutzungsbedingungen" for the free PDFs). The site routes are `/legal`, `/imprint`, `/privacy`, `/order`, with no terms page. The PDFs themselves (Allgemeine Festlegungen 6.1d, APERAK AHB 1.1) carry only a disclaimer that *"Die PDF-Datei ist das allein gültige Dokument"* and that the Word version may become paid later. They contain no copyright or licence notice.
- Who holds the rights is unclear: the site operator is Energie Codes und Services GmbH, while the documents name "Autor: BDEW".

**Verdict on question 1b:**
- Downloading the files for personal reading is clearly intended, since they are free and need no login.
- Using them inside a product, even a local RAG index, is not covered by any licence. The site text formally reserves "in eigenen Produkten verwendet werden" to the rights holder.
- **(interpretation)** Indexing them in a private, local, non-redistributed course-project knowledge base is low-risk in practice, but it is *unlicensed*. Before a commercial MVP or any public deployment, get written permission from Energie Codes und Services GmbH / BDEW. §60d UrhG (text and data mining for research) and §44b UrhG (general TDM, subject to a machine-readable opt-out) may be relevant, but I did not verify whether they apply. This needs a lawyer.

### 1c Current format version and the next release
- **Release cycle** (Allgemeine Festlegungen 6.1d, §2.5): change management happens up to twice a year, with go-live dates on **1 October** (consultation 01.02, publication 01.04) and **1 April** (consultation 01.08, publication 01.10). In practice the dates *"können … geringfügig variieren"*.
- **Valid on 2026-10-13:** the set that took effect on **01.10.2026** (BNetzA Mitteilung Nr. 56, published 01.04.2026, *"Inkrafttreten überarbeiteter Nachrichtentypversionen zum 01.10.2026"*). The bdew-mako.de API shows these documents with `validFrom 2026-10-01` and `validTo null`:

  | Message | AHB | MIG |
  |---|---|---|
  | UTILMD Strom | AHB Strom 2.2 (consolidated version with error corrections, Stand 29.06.2026) | MIG S2.2 (Stand 06.08.2026) |
  | UTILMD Gas | AHB Gas 1.2 | MIG G1.2 |
  | MSCONS | AHB 3.2 | MIG 2.5 |
  | APERAK | AHB 1.1 | MIG 2.2 |
  | CONTRL | AHB 1.0 (valid since 01.10.2025, extraordinary publication 11.12.2025) | MIG 2.0b (valid since 01.10.2022) |
  | General | Allgemeine Festlegungen 6.1d; Anwendungsübersicht der Prüfidentifikatoren 4.0 (Stand 12.08.2026); EBD und Codelisten 4.3 (Stand 23.06.2026) | |

- **Next release:** BNetzA Mitteilung Nr. 58 (01.10.2026) covers *"Inkrafttreten … zum 01.04.2027"*. It says: *"EDIFACT: Zum 1. Oktober 2026 erfolgt keine Veröffentlichung neuer Dokumente. Damit ergibt sich zum 1. April 2027 kein Anpassungsbedarf."* The same applies to the API-Webdienste. Only Redispatch ActivationDocument AWT 1.1g and *Regelungen zum Übertragungsweg* 1.11 (mTLS certificate usage) change on 01.04.2027. The API agrees: only 3 documents have `validFrom 2027-04-01`. So the 01.10.2026 EDIFACT set stays current until at least 01.10.2027 **(interpretation)**.
- **Names like "FV2504" or "FV2510":** they appear neither in the bdew-mako.de document index nor in the PDFs I read nor in BNetzA's notices (0 hits for `FV2`). They are *industry or vendor shorthand*. The official way to refer to a release is the go-live date plus per-document version numbers. Note that the shorthand is misleading for 2025: the April 2025 release was announced for 04.04.2025 (Mitteilung Nr. 46) but was moved to **06.06.2025** (Mitteilung Nr. 47: *"alle bislang für ein Inkrafttreten zum 04.04.2025 vorgesehenen Umsetzungsinhalte [sind] stattdessen zum 06.06.2025 einzuführen"*).
- Version scheme (AF 6.1d §2.3): `PX.Yz`. P = "S"/"G" prefix (UTILMD only, from 01.10.2023). X = EDIFACT directory change or major rework. Y = structural change. z = text change (lowercase letter).

### 1d Formats
- **PDF:** binding, free. *"Die PDF-Datei ist das allein gültige Dokument."* (AF 6.1d, APERAK AHB 1.1)
- **DOCX / XLSX "informatorische Lesefassung":** free for now, *"unter dem Vorbehalt, zukünftig eine kostenpflichtige Veröffentlichung … einzuführen"*.
- **XML (MIG/AHB):** paid. The APERAK AHB says: *"Zusätzlich werden zur PDF-Datei auch XML-Dateien als optionale Unterstützung gegen Entgelt veröffentlicht."* The `/order` page offers a *"1 Jahres-Abonnement für die digital verarbeitbaren EDIFACT-Datenformate (XML-Dateien)"*. In the API, all `text/xml` entries have `isFree:false`.
- **XSD:** Redispatch 2.0 XSDs are free (`isFree:true`).
- **OpenAPI:** API-Webdienste Strom and Verzeichnisdienst are published on GitHub: https://github.com/EDI-Energy/api-electricity and https://edi-energy.github.io/api-electricity/aktuell-gueltig/. The repository has no LICENSE file (`license: null` per the GitHub API).

---

## 2. BDEW Anwendungshilfen (application guides)
- The overview page https://www.bdew.de/service/anwendungshilfen/ says: *"Hier finden Sie umfangreiche Leitfäden, Anwendungs- und Umsetzungshilfen … Mitglieder finden weitere Unterlagen im BDEW plus-Bereich nach der Anmeldung."* So the access model is **mixed**: some guides are public, others are for members only.
- Example of a public guide: "Identifikatoren in der Marktkommunikation", v1.2, 07.02.2025. https://www.bdew.de/service/anwendungshilfen/identifikatoren-in-der-marktkommunikation/ (PDF: https://www.bdew.de/media/documents/AWH_Identifikatoren-in-der-Marktkommunikation_Version.1.2.pdf). On 2026-10-13 this is still the version linked.
- **Licence:** none. The bdew.de imprint, section 3 "Urheberrecht", says: *"Die Inhalte dieser Website sind urheberrechtlich geschützt. Eine Nutzung über die gesetzlich zulässigen Fälle hinaus bedarf der Zustimmung des jeweiligen Rechteinhabers, soweit für einzelne Inhalte nicht ausdrücklich eine weitergehende Nutzung gestattet wird."* https://www.bdew.de/impressum/
- Some guides are also published on bdew-mako.de, e.g. *"BDEW-Anwendungshilfe Einführungsszenario … zum 01. Oktober 2026 in der UTILMD"*, valid from 2026-09-22. The same bdew-mako.de terms apply to them (see 1b).

---

## 3. BNetzA determinations (GPKE, WiM, MaBiS)

### Current versions (as stated on the BNetzA pages on 2026-10-13)

| Process | Currently valid version | Valid since | Previous version |
|---|---|---|---|
| **GPKE** | BK6-24-174 (decision 24.10.2024) for Teil 1–3; **Teil 4 per BK6-22-024** (21.03.2024); plus Mitteilung Nr. 4 of 06.12.2024 | 06.06.2025 | BK6-22-128, 01.10.2023–05.06.2025 |
| **WiM Strom** | BK6-24-174 (24.10.2024) + Mitteilung Nr. 4 of 06.12.2024 | 06.06.2025 | BK6-22-128, 01.10.2023–05.06.2025 |
| **MaBiS** | BK6-24-174 (24.10.2024) + Mitteilung Nr. 4 of 06.12.2024 | 06.06.2025 | BK6-20-160, 01.10.2022–05.06.2025 |

- GPKE: https://www.bundesnetzagentur.de/DE/Beschlusskammern/BK06/BK6_83_Zug_Mess/831_gpke/gpke_node.html. Its *Lesefassung* (reading version) PDFs:
  - Teil 1: `…/2024/BK6-24-174/Beschluss/BK6-24-174_GPKE_Teil1_Lesefassung.pdf`
  - Teil 2: `…/BK6-24-174_GPKE_Teil2_Lesefassung.pdf`
  - Teil 3: `…/BK6-24-174_GPKE_Teil3_Lesefassung.pdf`
  - Teil 4: `…/2022/BK6-22-024/Beschluss/Anlage1d_GPKE_Teil4.pdf`
- WiM: https://www.bundesnetzagentur.de/DE/Beschlusskammern/BK06/BK6_83_Zug_Mess/834_wim/BK6_WiM_node_neu.html. PDFs: `BK6-24-174_WiM_Teil1_Lesefassung_korr.pdf` and `BK6-24-174_WiM_Teil2_Lesefassung.pdf`.
- MaBiS: https://www.bundesnetzagentur.de/DE/Beschlusskammern/BK06/BK6_83_Zug_Mess/833_mabis/mabis_node.html (Anlage 3, MaBiS Lesefassung).
- LFW24 determination: **BK6-22-024** (decision 21.03.2024). https://www.bundesnetzagentur.de/779566
- Ongoing proceeding: **BK6-24-210 "MaBiS-Hub"**, opened 02.10.2024. It will change GPKE, WiM and MaBiS again. I did not verify its status.
- Recent GPKE notices: Nr. 73 (07.07.2026) on Energy Sharing under §42c EnWG; Nr. 72 (05.02.2026) on the Mehr-/Mindermengenpreis guide.

### Public availability and reuse
- All determinations and annexes are free PDFs on bundesnetzagentur.de. No login is needed.
- §5(1) UrhG (https://www.gesetze-im-internet.de/urhg/__5.html): *"Gesetze, Verordnungen, amtliche Erlasse und Bekanntmachungen sowie Entscheidungen und amtlich verfaßte Leitsätze zu Entscheidungen genießen keinen urheberrechtlichen Schutz."* §5(2) extends this to other official works published for general information, subject to the bans on modification and the attribution rules of §§62, 63.
- The BNetzA imprint (https://www.bundesnetzagentur.de/DE/Service/Impressum/start.html) says the opposite in general terms: *"An allen Seiten dieses Internetauftritts … besitzt die Bundesnetzagentur das Urheberrecht"*. It also says: *"Die Inhalte des Internetauftritts stehen, soweit nicht anders gekennzeichnet, unter der Creative Commons Namensnennung-Keine Bearbeitung 4.0 Deutschland Lizenz"* and that .xls/.xlsx/.csv data is under *Datenlizenz Deutschland – Namensnennung – Version 4.0* (wording as on the imprint page).
- **(interpretation)** A Festlegung is an administrative act (*Verwaltungsakt*) by a Beschlusskammer. It is very likely an "Entscheidung" or "amtlicher Erlass" under §5(1), and the annexes (GPKE/WiM/MaBiS) are part of the operative decision. BNetzA itself does not state this. The conservative basis for the README is: **cite the source, do not alter the documents (BY-ND), and treat §5 UrhG as an additional argument.** Storing them verbatim in a KB and quoting them with attribution is compatible with both readings.

---

## 4. 24-hour supplier switch (LFW24) and process deadlines

### Start date
- **06.06.2025**, not 04.04.2025. BNetzA, BK6-22-024 page: *"Der beschleunigte werktägliche Lieferantenwechsel in 24 Stunden ist ab dem 06.06.2025 nach dem Beschluss BK6-22-024 nebst Anlagen und gemäß Mitteilung Nr. 4 vom 06.12.2024 abzuwickeln."* https://www.bundesnetzagentur.de/779566
- Legal basis: §20a Abs. 2 EnWG. *"spätestens ab dem 1. Januar 2026 [muss] der technische Vorgang des Stromlieferantenwechsels binnen 24 Stunden durchführbar und an jedem Werktag möglich sein"* (BK6-22-024 opening page).
- What changed (from the opening page): MPES was merged into GPKE. GPKE was restructured into Teil 1–4. A new upstream process "Ermittlung der MaLo-ID" runs via API within 2 hours. Balancing switched to the synchronous model only. The NB is no longer the central distributor of master data.

### Working-day definition
This definition is identical in GPKE Teil 1 §7 (BK6-24-174), WiM, and the EDI@Energy Allgemeine Festlegungen 6.1d glossary:
> "**Werktag (WT):** darunter sind alle Tage zu verstehen, die kein Samstag, Sonntag oder gesetzlicher Feiertag sind. Wenn in einem Bundesland ein Tag als Feiertag ausgewiesen wird, gilt dieser Tag bundesweit als Feiertag. Der 24.12. und der 31.12. eines jeden Jahres gelten als Feiertage."
> "**Tag (T):** dies beinhaltet sämtliche Werktage, Samstage, Sonntage und gesetzliche Feiertage."

What this means:
- Saturday is **not** a WT.
- Holidays are the **union of all 16 Bundesländer's** statutory holidays, not just the national ones, **plus 24.12 and 31.12**.
- *Zuordnungsbeginn* and *Zuordnungsende* (start and end of an assignment) are always 00:00 of a day. Example from the source: a move-out on the 14th means *Zuordnungsende* = the 15th at 00:00.
- **ÜT** comes from the positive AS4 delivery receipt, or the API response. **ÜZ** is the same with the time of day.

### Deadlines (current GPKE Teil 2, BK6-24-174 Lesefassung; same wording as BK6-22-024 Anlage 1b)

| Process step | Deadline |
|---|---|
| Ermittlung der MaLo-ID (API): NB response | latest ÜZ = **2 hours** after the ÜZ of the request |
| Kündigung (contract termination): LFA answer | latest ÜT = **1st WT after the ÜT** of the termination |
| Lieferbeginn, step 1 Anmeldung (all MaLo except EEG cases) | latest ÜT = **the day before the last WT before the Zuordnungsbeginn** |
| Lieferbeginn, step 2: NB informs LFN that another LF is assigned | latest ÜZ = **07:00 on the 1st WT** after the ÜT of step 1 |
| Lieferbeginn, step 4: LFA answers the end-of-assignment request | latest ÜZ = **09:00 on the 1st WT** after the ÜT of step 1. Silence counts as confirmation. |
| Lieferbeginn, step 5/6: NB confirms or rejects | latest ÜZ = **11:00 on the 1st WT** after the ÜT of step 1 |
| Lieferbeginn, step 10: NB ends LFA's assignment | latest ÜZ = **12:00 on the 1st WT** after the ÜT of step 1 |
| Lieferende LF→NB, step 1 Abmeldung (non-EEG) | latest ÜT = **the day before the last WT before the Zuordnungsende** |
| Lieferende LF→NB, step 2/3: NB confirms or rejects | latest ÜZ = **06:00 on the 1st WT** after the ÜT of step 1 (the PDF table extracted with interleaved columns, so this is **partially verified**) |
| Lieferende NB→LF, announcement (non-EEG) | latest ÜT = the day before the last WT before the Zuordnungsende |
| EEG MaLo / tranches | depends on the sales form: "Tag vor dem letzten WT", **1 month** before, or **5th WT** before; some cases require the 1st of a month. See the table "Fristen für die Anmeldung … bei EEG-Marktlokationen" in GPKE Teil 2. |
| Other variants in GPKE Teil 2 | 15:00–16:00 and 17:00 on the 1st WT (Ersatz-/Grundversorgung, EEG direct-marketing steps); 00:00 of the **61st WT** (Neuanlage) |

### WiM (MSB change), BK6-24-174 WiM Teil 1, "SD: Beginn Messstellenbetrieb"
The PDF table extracted with interleaved columns, so this section is **partially verified**:
- Anmeldung MSBN → NB: latest ÜT = **15th WT before** the requested Zuordnungsbeginn. For a first-time installation, the text near it says **7th WT before**.
- NB answer: latest ÜT = **5th WT after** the ÜT of step 1.
- Device takeover or change must fall within a corridor ("Realisierungskorridor") from the **9th WT before to the 9th WT after** the confirmed Zuordnungsbeginn.

### Worked examples for "Tag vor dem letzten WT vor dem Zuordnungsbeginn" (my calculation, applying the definitions above)
- Zuordnungsbeginn Mon 19.10.2026 → last WT before it = Fri 16.10 → latest ÜT = **Thu 15.10**.
- Zuordnungsbeginn Tue 20.10.2026 → last WT before it = Mon 19.10 → latest ÜT = **Sun 18.10**. The deadline day can be a non-WT, because "Tag" means any calendar day.
- Zuordnungsbeginn Mon 28.12.2026 → 27.12 (Sun), 26.12 (Sat, holiday), 25.12 (holiday) and 24.12 (MaKo holiday) are all excluded, so the last WT = Wed 23.12 → latest ÜT = **Tue 22.12.2026**.

---

## 5. Identifiers

The source for MaLo, NeLo, NeBe, Ressourcen-IDs, MP-ID and Paket-ID is the **BDEW-Anwendungshilfe "Identifikatoren in der Marktkommunikation – Bildungsvorschriften und Vergabeprozesse", Version 1.2, 07.02.2025**. https://www.bdew.de/media/documents/AWH_Identifikatoren-in-der-Marktkommunikation_Version.1.2.pdf

### MaLo-ID (§3)
- *"rein nummerische, 11-stellige Identifikationsnummer"*:
  - Position 1: 1–9 (**4–9 = BDEW, 1–3 = DVGW**). *"Die Angabe der Vergabestelle gibt keinen Rückschluss auf die Energieart."*
  - Positions 2–10: 0–9.
  - Position 11: check digit.
- Used for market locations (*Marktlokationen*) in electricity and gas, and for tranches in electricity. The NB requests and assigns the ID. It never changes, even if the network operator changes.
- Issuers: Energie Codes und Services GmbH (https://bdew-codes.de/) and DVGW Services und Consult GmbH (https://codevergabe.dvgw-sc.de/). ECS offers an online check-digit calculator.
- **Check digit, "Lok- und Waggon-Kennzeichnungsverfahren" (§8.1), quoted verbatim:**
  > a) Quersumme aller Ziffern in ungerader Position
  > b) Quersumme aller Ziffern auf gerader Position multipliziert mit 2
  > c) Summe von a) und b)
  > d) Differenz von c) zum nächsten Vielfachen von 10 (ergibt sich hier 10, wird die Prüfziffer 0 genommen)
  > Beispiel: MaLo-ID: 4 1 3 7 3 5 5 9 2 4 Prüfziffer — a) 4+3+3+5+2 = 17; b) (1+7+5+9+4)·2 = 52; c) 69; d) 70−69 = 1 → **41373559241**
- The same method is used for the 13-digit BDEW/DVGW MP-ID (codenumber). Positions 1–2 are 99 = BDEW/Strom or 98 = DVGW/Gas. Position 13 is the check digit. GS1 GLNs use GS1's own check-digit method instead.

### NeLo-ID, NeBe-ID, Ressourcen-ID, Paket-ID (§4–7)
- All are 11 alphanumeric characters:
  - Position 1: type code. **E** = Netzlokation, **F** = Netzbereich, **A** = Cluster Ressource, **B** = Steuergruppe, **C** = Steuerbare Ressource (SR-ID), **D** = Technische Ressource (TR-ID). For Paket-IDs, **P** is followed by **9** (BDEW/Strom) in position 2.
  - Positions 2–10 (Paket-ID: 3–10): 0–9 and A–Z.
  - Position 11: numeric check digit.
- **ASCII method (§8.2):** convert letters to their ASCII value, then sum the values in odd positions + 2 × the sum of values in even positions, then take the distance to the next multiple of 10 (10 becomes 0). Example: `A113735592` → odd: 65+1+7+5+9 = 87; even: (1+3+3+5+2)·2 = 28; 87+28 = 115; 120−115 = **5** → `A1137355925`.
- NeLo issuance started 15.02.2023 (BK6-22-128). NeBe issuance started 20.02.2025 (BK6-22-300). Issuer: Energie Codes und Services GmbH only.
- Relevance: GPKE Teil 2 "Ermittlung der MaLo-ID" requires the NB to return *"ggf. NeLo-ID, TR-ID, SR-ID"*.

### MeLo-ID / Zählpunktbezeichnung
- Allgemeine Festlegungen 6.1d §2.19: *"Als ID für die Objekte Messlokation und MaBiS-ZP wird die Zählpunktbezeichnung verwendet. Die Angabe der Zählpunktbezeichnung muss immer gemäß VDE-AR-N 4400 Messwesen Strom (MeteringCode) bzw. G2000 erfolgen."* The glossary says: *"Eine eindeutige, nicht temporäre alphanumerische Codierung. Die Bildung … erfolgt nach der 'FNN Anwendungsregel Messwesen Strom'."*
- EBD 4.3, [MeLo-ID-Prüfung]: *"Die Übereinstimmung der MeLo-ID liegt vor, wenn die vollständige **33-stellige** Zeichenkette übereinstimmt."*
- **Unverified:** the internal structure (commonly described as "DE" + network-operator number + postcode + meter-point number) and whether there is a check digit. Both are defined in VDE-AR-N 4400, a paid VDE FNN standard that I did not access. The BDEW identifier guide does **not** cover the MeLo-ID.

### Who defines what
- MaLo/MP/NeLo/NeBe/Ressourcen/Paket-ID: BDEW AWH, under BNetzA determinations (BK6-16-200 for MaLo, BK6-22-128, BK6-22-300). Issuance: Energie Codes und Services GmbH (BDEW) and DVGW SC (gas, and MaLo with prefix 1–3).
- MeLo/Zählpunktbezeichnung: VDE FNN (VDE-AR-N 4400), and DVGW G2000 for gas.

---

## 6. MsbG
- Official URL: **https://www.gesetze-im-internet.de/messbg/**. Full text: https://www.gesetze-im-internet.de/messbg/BJNR203410016.html. Downloads: `…/messbg/MsbG.pdf` (application/pdf) and `…/messbg/xml.zip` (application/zip). EPUB is also offered.
- Status line: *"Messstellenbetriebsgesetz vom 29. August 2016 (BGBl. I S. 2034), das zuletzt durch Artikel 17 des Gesetzes vom 18. Dezember 2025 (BGBl. 2025 I Nr. 347) geändert worden ist."*
- Copyright: §5(1) UrhG: *"Gesetze … genießen keinen urheberrechtlichen Schutz."* https://www.gesetze-im-internet.de/urhg/__5.html → **public domain in Germany. Verified.** gesetze-im-internet.de presents a "nichtamtliches Inhaltsverzeichnis", and its texts are not the official BGBl version.

---

## 7. APERAK error codes and Prüfidentifikatoren
- **Error codes:** APERAK Anwendungshandbuch **1.1** (MIG 2.2, valid from 01.10.2026), **chapter 4.3 "Fehlercodes in ERC-Segment einer APERAK-Nachricht"**. *"Folgende Fehlercodes sind als Ablehnungsgründe zu nutzen und in DE9321 des ERC-Segments anzugeben."* Each code has an "Art" (AHB, Zuordnung or Übernahme error) and "Prozess" (I = initial, F = follow-up) column.
  - Codes present: Z10, Z14–Z21, Z24–Z27, Z29–Z31, Z33–Z35, Z37–Z44.
  - Examples: Z10 "ID unbekannt"; Z14 "Objekt im IT-System nicht gefunden"; Z15 "… nicht eindeutig"; Z16 "Objekt nicht mehr im Netzgebiet"; Z17/Z18 "Absender/Empfänger ist zum angegebenen Zeitintervall … nicht zugeordnet"; Z29 "Erforderliche Angabe für diesen Anwendungsfall fehlt"; Z35 "Format nicht eingehalten"; Z39 "Code nicht aus erlaubtem Wertebereich"; Z41 "Zeitangabe unplausibel".
  - Seven AHB error codes (Z21, Z29, Z35, Z38, Z39, Z40, Z41) require an "Ortsangabe des AHB-Fehlers" in FTX (AHB §2.1.2).
  - Download: `https://www.bdew-mako.de/api/downloadFile/12147` (PDF, free). It is also attached to BNetzA Mitteilung Nr. 56.
- **CONTRL** (syntax errors) is separate: CONTRL AHB 1.0 / MIG 2.0b.
- **Prüfidentifikatoren:** *"Jeder Geschäftsvorfall einer Übertragungsdatei muss den entsprechenden Prüfidentifikator enthalten."* (APERAK AHB 1.1 §2.1). The master list is the **"Anwendungsübersicht der Prüfidentifikatoren" 4.0** (consolidated, Stand 12.08.2026, fileId 12308). Its Table 1 maps each Prüfidentifikator to its process step and API web service. For example:
  - 55001 Anmeldung verb. MaLo (GPKE Teil 2 Lieferbeginn, step 1)
  - 55002 Bestätigung (step 5, EBD E_0623)
  - 55003 Ablehnung (step 6)
  - 55004/55005/55006 Abmeldung / Bestätigung / Ablehnung (Lieferende LF→NB)
  - 55077 Anmeldung erz. MaLo

  Tables 2–4 cover tuple overview, object properties and extended assignment logic. An XLSX "informatorische Lesefassung" is free.
- **Answer codes and decision trees:** "Entscheidungsbaum-Diagramme und Codelisten für die Antwortnachrichten" **4.3** (Stand 23.06.2026, fileId 12242, 831 pages). It defines the E_xxxx diagrams (e.g. E_0594 "Anfrage vom LF prüfen", E_0607 "Abmeldung prüfen", E_0614 "Kündigung Vertrag prüfen") with answer codes (A01, A02, …). The IDs like "E_xxxx" in the question are **EBD diagram numbers, not APERAK error codes**.
- All of these are public in the sense of free PDFs. The licence caveat from 1b applies.

---

## Implications for the project

### What the knowledge base may include
| Source | Include? | Caveat |
|---|---|---|
| MsbG, EnWG, other federal laws (gesetze-im-internet.de, PDF/XML) | Yes | §5(1) UrhG, public domain. Note the "nichtamtlich" disclaimer. |
| BNetzA determinations + GPKE/WiM/MaBiS *Lesefassungen* (BK6-24-174, BK6-22-024 Teil 4), BNetzA Mitteilungen | Yes | Cite the source, keep the text unaltered (CC BY-ND 4.0 DE per the imprint). §5 UrhG is very likely to apply as well. |
| EDI@Energy PDFs (AHB/MIG UTILMD, MSCONS, APERAK, CONTRL; AF; Prüfi-Übersicht; EBD) | **Local course KB only** | Free download, but **no licence**. The terms forbid "Verwendung in eigenen Produkten" without permission. Do not commit them to git or redistribute them. Before any commercial MVP, get written permission from Energie Codes und Services GmbH / BDEW. |
| EDI@Energy XML MIG/AHB | No | Paid subscription. |
| BDEW Anwendungshilfen (public ones, e.g. Identifikatoren v1.2) | Local only | Same as EDI@Energy: copyrighted, no licence. |
| VDE-AR-N 4400 (MeteringCode) | No | Paid VDE standard. |

The ingest pipeline can use `GET https://www.bdew-mako.de/api/documents` (filter `isFree:true`, `fileType=application/pdf`, and `validFrom ≤ today < validTo` or `validTo null`) together with `/api/downloadFile/{fileId}`. That fits the "real-time / automated KB updates" optional task, **subject to the licence caveat**. Store `validFrom`/`validTo` as chunk metadata for structured retrieval (e.g. "which UTILMD AHB applies on date X").

### Deadline calculator: what to implement
1. **Working-day predicate:** `is_wt(d)` is true only if d is not a Saturday, not a Sunday, not 24.12, not 31.12, and not a public holiday in **any** of the 16 Bundesländer.
   - The holiday table is an external dependency that these documents do not provide. Options: the `holidays` Python package with all states merged, or hard-coded union rules.
   - The union includes regional days such as Heilige Drei Könige, Frauentag (BE/MV), Fronleichnam, Mariä Himmelfahrt, Weltkindertag (TH), Reformationstag, Allerheiligen, Buß- und Bettag (SN).
   - Open point: city-level days such as Augsburger Friedensfest (see below).
2. **Primitives:**
   - `nth_wt_after(day, n)`
   - `nth_wt_before(day, n)`
   - `last_wt_before(day)`
   - `day_before_last_wt_before(day)` = `last_wt_before(day) − 1 calendar day`
   - a clock time on the 1st WT after an ÜT (07:00, 09:00, 11:00, 12:00, 06:00, 15:00–17:00)
   - `+2h` for the MaLo-ID lookup
3. **Rule table** (data, not code), with the source cited per row:
   - GPKE Anmeldung/Abmeldung non-EEG: latest ÜT = day before the last WT before the start or end date.
   - Kündigung answer: 1st WT after ÜT.
   - NB/LFA reply times on the 1st WT after ÜT: 07:00, 09:00, 11:00, 12:00.
   - Abmeldung answer: 06:00 on the 1st WT.
   - MaLo-Ermittlung: 2 h.
   - EEG: 1 month / 5th WT / 1st of month.
   - WiM: 15th WT before (7th WT before for a first installation); NB answer 5th WT after; ±9 WT corridor.
4. **Inputs** are ÜT/ÜZ, i.e. the date from the AS4 receipt, not the date the file was sent. Assignment dates are always 00:00 local German time.
5. **Tests:** the three worked examples in section 4 (19.10.2026 → Thu 15.10; 20.10.2026 → Sun 18.10; 28.12.2026 → Tue 22.12).

### ID validator: what to implement
```python
def lok_waggon_check_digit(body: str) -> int:        # MaLo-ID (10 digits), MP-ID (12 digits)
    odd  = sum(int(c) for c in body[0::2])            # positions 1,3,5,...
    even = sum(int(c) for c in body[1::2])            # positions 2,4,6,...
    return (10 - (odd + 2 * even) % 10) % 10          # NOT Luhn: doubles the SUM, no digit-sum of products

def ascii_check_digit(body: str) -> int:             # NeLo/NeBe/TR/SR/SG/CR/Paket (10 chars)
    vals = [ord(c) if c.isalpha() else int(c) for c in body]
    return (10 - (sum(vals[0::2]) + 2 * sum(vals[1::2])) % 10) % 10
```
- Both official examples were checked by running the code: `4137355924 → 1` and `A113735592 → 5`.
- **MaLo-ID:** `^[1-9]\d{10}$` and the check digit matches. Report the issuer from position 1 (4–9 BDEW, 1–3 DVGW). **Do not use a Luhn library.**
- **MP-ID:** `^9[89]\d{11}$` and the Lok/Waggon check digit (BDEW/DVGW codes). A GLN uses the GS1 check digit instead.
- **NeLo/NeBe/Ressourcen:** `^[EFABCD][0-9A-Z]{9}\d$` and the ASCII check digit.
- **Paket-ID:** `^P9[0-9A-Z]{8}\d$` and the ASCII check digit.
- **MeLo-ID:** length 33 + alphanumeric only. Do **not** claim structural or check-digit validation (unverified, defined in a paid VDE standard).

### Licence caveats for the README
- "EDI@Energy documents © BDEW / Energie Codes und Services GmbH, downloaded free of charge from bdew-mako.de. They are not redistributed in this repository. No licence was granted, and their use in products requires permission of the rights holder (bdew-mako.de/legal)."
- "BNetzA determinations: source bundesnetzagentur.de, reproduced unaltered (CC BY-ND 4.0 DE; official works under §5 UrhG)."
- "Laws: gesetze-im-internet.de, non-official text, public domain under §5(1) UrhG."
- Add `data/raw/` (or at least its EDI@Energy and BDEW subfolders) to `.gitignore`.
- The chatbot is not legal advice. The binding documents are the PDFs (*"Die PDF-Datei ist das allein gültige Dokument"*).

---

## Open points (not verified)
1. **Is a private, local RAG index of EDI@Energy PDFs allowed?** No source answers this. The terms forbid use "in eigenen Produkten" without permission. Whether §44b/§60d UrhG (text and data mining) cover this was not checked. → Ask Energie Codes und Services GmbH in writing before any commercial use.
2. **MeLo-ID / Zählpunktbezeichnung internal structure and check digit.** Only "33 characters" and "per VDE-AR-N 4400 / FNN" are verified.
3. **Do BNetzA Festlegungen fall under §5(1) UrhG?** This is a legal classification (*Entscheidung / amtlicher Erlass*) that no source confirms. BNetzA's own imprint claims copyright under CC BY-ND.
4. **City-level holidays** (e.g. Augsburger Friedensfest, 8 August, statutory only in the city of Augsburg). Does "Wenn in einem Bundesland ein Tag als Feiertag ausgewiesen wird" include them? Not stated.
5. **WiM deadlines** (15th/7th/5th WT, ±9 WT) and the GPKE Lieferende NB answer (06:00 on the 1st WT) were read from PDF tables whose columns extracted interleaved. Re-read the PDF pages visually before encoding them: WiM Teil 1 pp. 23–26; GPKE Teil 2 "SD: Lieferende von LF an NB".
6. **"FV" format-version names** have no official definition. If the app uses them, define them in the app's own glossary (e.g. "FV2610 = documents valid from 01.10.2026").
7. **BK6-24-210 (MaBiS-Hub) status:** its determination was planned for 2026. I did not verify whether it has been issued or when it takes effect. It will change GPKE, WiM and MaBiS.
8. **GeLi Gas and WiM Gas deadlines** were not researched (scope: electricity).
