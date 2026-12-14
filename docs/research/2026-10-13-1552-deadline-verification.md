# MaKo deadlines: visual verification (2026-10-13)

This follows up on [2026-10-13-1254-mako-facts-and-licences.md](2026-10-13-1254-mako-facts-and-licences.md), section 4 and "Open points" item 5. That research marked several WiM and GPKE deadlines as **partially verified**, because text extraction interleaved the columns of the PDF tables.

**Method.** I rendered the relevant pages of the local PDFs to PNG at 2x zoom with PyMuPDF and read the *Frist* column from the images. Every quote below is from those images. Page numbers are the printed "Seite X von Y", which matches the PDF page index in all three files. The reference implementation is `hupe1980/mako`, crate `crates/mako-fristen`, at commit `a06c825` (2026-10-10), files `src/lib.rs`, `src/vorlauf.rs`, `src/antwort.rs` and `src/abmeldung.rs`. When a statement is my interpretation or my own calculation rather than the source's wording, it is marked **(interpretation)**. None of this is legal advice.

Sources (all BK6-24-174, Lesefassung):
- `data/raw/wim-teil1.pdf`: WiM Strom Teil 1, Anlage 2a (91 pages)
- `data/raw/gpke-teil2.pdf`: GPKE Teil 2, Anlage 1b (115 pages)
- `data/raw/gpke-teil1.pdf`: GPKE Teil 1, Anlage 1a (32 pages)

Abbreviations: ÜT = day the transfer file is received; ÜZ = date and time it is received; WT = Werktag; T = calendar day; MSBN/MSBA = new/old metering point operator; gMSB = default (*grundzuständiger*) MSB; LFN/LFA = new/old supplier; NB = network operator.

---

## Summary

| # | Item | Rule (as the source states it) | Source page | Status | mako-fristen |
|---|---|---|---|---|---|
| 1 | WiM Anmeldung MSBN → NB | latest ÜT = **15th WT before** the requested Zuordnungsbeginn; for an **erstmalige Einrichtung** of the Messstellenbetrieb, the **7th WT before** | WiM T1 pp. 23–24 (Kap. 2.3.2 Nr. 1) | **verified** | agrees (`ANMELDUNG_WT = 15`, `ANMELDUNG_ERSTMALIG_WT = 7`) |
| 2 | WiM NB answer to the Anmeldung | latest ÜT = **5th WT after the ÜT** of Nr. 1 | WiM T1 p. 24 (2.3.2 Nr. 2) | **verified** | agrees (55042 → `EndOfWerktag(5)`) |
| 3 | WiM Realisierungskorridor | requested takeover/change date lies **from the 9th WT before to the 9th WT after** the Zuordnungsbeginn the NB confirmed in Nr. 2 | WiM T1 pp. 26–27 (2.3.2 Nr. 5/6); repeated p. 50 (3.2.2 Nr. 1) | **verified** | agrees (`Korridor(9)`) |
| 4 | Other WiM deadlines (Kündigung, Beginn, Ende, Geräteübernahme) | see section 4: 3 / 10 / 1 / 11 / 20 / 7 / 8–5 / 1 / 1 / 1 / 4 / 3 / 2 WT, plus 28 T | WiM T1 pp. 20, 28, 30–32, 34–35, 50 | **verified** (newly listed) | agrees on every row it models; 3 rows **not modelled** (see section 4) |
| 5 | GPKE Lieferende LF → NB: NB confirms or rejects | latest ÜZ = **06:00 on the 1st WT after the ÜT** of Nr. 1 (same for Nr. 2 confirmation and Nr. 3 rejection) | GPKE T2 p. 56 (2.5.1.2 Nr. 2/3) | **verified** | agrees (55004 → `WerktagAt{1, 06:00}`) |
| 6 | GPKE Lieferbeginn | Anmeldung: latest ÜT = **the day before the last WT before** the Zuordnungsbeginn (non-EEG). Replies on the 1st WT after the ÜT of Nr. 1: **07:00** (Nr. 2), **09:00** (Nr. 4), **11:00** (Nr. 5/6), **12:00** (Nr. 10) | GPKE T2 pp. 18, 20–23 (2.1.2) | **verified** | agrees on 09:00 and 11:00; 07:00, 12:00 and the Anmeldung lead time are **not modelled** |
| 7 | Werktag definition | not Sat, Sun or a public holiday; a holiday in any Bundesland counts nationwide; 24.12 and 31.12 count as holidays | GPKE T1 p. 27 (Kap. 7); WiM T1 p. 11 (glossary) | **verified** | agrees; hard-coded holiday list (section 7) |

**Result:** none of the seven items needed correcting. mako-fristen disagrees with **none** of the verified rules. It does not model some of them (listed per item); a missing rule is a gap, not a conflict.

---

## 1. WiM Anmeldung (MSBN → NB): 15th / 7th WT before

WiM Teil 1, Kap. 2.3.2 "SD: Beginn Messstellenbetrieb", table row Nr. 1 "Anmeldung". The Frist cell starts on p. 23 and continues on p. 24.

> p. 23: "Spätester ÜT ist der 15. WT vor dem vom MSBN gewünschten Zuordnungsbeginn."
> p. 24 (same cell): "Bei erstmaliger Einrichtung des Messstellen-betriebes: spätester ÜT ist der 7. WT vor dem vom MSBN gewünschten Zuordnungsbeginn."

The 7-WT rule is in the Frist cell itself, not in nearby text as the earlier note said. The Hinweis column (p. 24) lists what the Anmeldung must state, including "3. Information, ob es sich um a. die erstmalige Einrichtung, b. die Wiederinbetriebnahme oder c. einen bereits bestehenden Messstellenbetrieb an dieser Messlokation handelt". So the 7-WT case applies **only to (a) erstmalige Einrichtung**. A Wiederinbetriebnahme falls under 15 WT **(interpretation)**: the Frist cell names only "erstmalige Einrichtung".

**Status:** verified.
**mako-fristen:** `vorlauf.rs` has `ANMELDUNG_WT = 15` (row `wim.anmeldung-msb`, PID 55042) and `ANMELDUNG_ERSTMALIG_WT = 7` (row `wim.anmeldung-msb.erstmalige-einrichtung`), both `LatestWerktageBefore` and anchored on `GewuenschterZuordnungsbeginn`. Its `sub_werktage` counts back from the anchor and excludes the anchor day, so "the n-th WT before" is the n-th Werktag strictly before it. **Agrees.**

## 2. WiM NB answer to the Anmeldung: 5th WT after the ÜT

WiM Teil 1, 2.3.2, Nr. 2 "Antwort auf Anmeldung", p. 24:

> "Unverzüglich, jedoch spätester ÜT ist der 5. WT nach dem ÜT von Nr. 1."

Nr. 3 and Nr. 4 (NB informs the MSBA and the LF about the provisional confirmation, pp. 25–26) are "Parallel zu Nr. 2".

**Status:** verified.
**mako-fristen:** `antwort.rs`, `WIM` table, trigger PID 55042, `FristShape::EndOfWerktag(5)`, which means the deadline runs to the end of the 5th WT after the arrival day. **Agrees.**

## 3. WiM Realisierungskorridor: ±9 WT

WiM Teil 1, 2.3.2, Nr. 5 "ref Gerätewechsel" (p. 26) and Nr. 6 "ref Geräteübernahme" (p. 27), Hinweis column. The Frist column for both rows is "--". The wording is the same in both rows:

> "Im Rahmen der Durchführung der Use-Cases „Geräteübernahme" bzw. „Gerätewechsel" muss der jeweils vom MSBN anzugebende gewünschte Übernahme- bzw. Wechselzeitpunkt in einem Zeitraum vom 9. WT vor bis zum 9. WT nach dem oben in Prozessschritt 2 vom NB bestätigten Zuordnungsbeginn liegen (Realisierungskorridor)."

Repeated in Kap. 3.2.2 "SD: Geräteübernahme", Nr. 1, p. 50: "Der Tag muss in einem Zeitraum vom 9. WT vor bis zum 9. WT nach dem in Prozessschritt 2 des Use-Case „Beginn Messstellenbetrieb" vom NB bestätigten Zuordnungsbeginn liegen. Die Uhrzeit ist mit 00:00 Uhr anzugeben."

Kap. 2.5.2 "SD: Verpflichtung gMSB" (p. 38) has a corridor of the same width with a **different anchor**: "in einem Zeitraum vom 9. WT vor bis zum 9. WT nach dem vorläufig bestätigten bzw. verschobenen Zuordnungsende liegen". This row says "kann" where 2.3.2 says "muss".

The corridor constrains a **date the MSBN chooses**, not a message's ÜT. It is a validity check ("is this date allowed?"), not a deadline.

**Status:** verified.
**mako-fristen:** `REALISIERUNGSKORRIDOR_WT = 9`, row `wim.realisierungskorridor`, `VorlaufShape::Korridor(9)`, anchor `BestaetigterZuordnungsbeginn`. The code opens the window at `sub_werktage(anchor, 9)` and closes it at `add_werktage(anchor, 9)`, both bounds inclusive. **Agrees** for 2.3.2. Nuance: its doc comment also cites 2.5.2 Nr. 1/2, but it has only the one row, anchored on the Zuordnungs*beginn*. It has no separate gMSB corridor anchored on the Zuordnungs*ende*. That is a modelling gap, not a conflicting number.

## 4. Other WiM deadlines (Kap. 2.2.2, 2.3.2, 2.4.2, 2.5.2, 3.2.2)

All quotes are from the Frist column. "Unverzüglich, jedoch" precedes most of them and is omitted here.

| UC / Nr. | Step (sender → receiver) | Frist (quote) | Page | mako-fristen |
|---|---|---|---|---|
| Kündigung MSB 2.2.2 Nr. 2 | Antwort der Kündigung (MSBA → MSBN) | "spätester ÜT ist der 3. WT nach dem ÜT von Nr. 1." | 20 | agrees: 55039 `EndOfWerktag(3)` |
| Beginn MSB 2.3.2 Nr. 7 | Mitteilung über Gesamtvorgang (MSBN → NB) | "spätester ÜT ist der 10. WT nach dem in Nr. 2 vom NB bestätigten Zuordnungsbeginn." | 28 | agrees: `wim.mitteilung-gesamtvorgang` `LatestWerktageAfter(10)` |
| 2.3.2 Nr. 8 | Antwort auf Mitteilung über Gesamtvorgang (NB → MSBN) | "spätester ÜT ist der 1. WT nach dem ÜT von Nr. 7." | 28 | agrees: 21010/21009 `EndOfWerktag(1)` |
| 2.3.2 Nr. 14 / 15 | Information über Scheitern der Zuordnung (NB → MSBA / LF) | "Unverzüglich nach dem ÜZ von Nr. 8, wenn Gesamtvorgang gescheitert." / "Parallel zu Nr. 14" | 29 | no fixed number |
| 2.3.2 Nr. 16 | Mitteilung über das Scheitern des Gesamtvorgangs (NB → MSBN, no report from the MSBN) | "Spätester ÜT ist der 11. WT nach dem in Nr. 2 vom NB bestätigten Zuordnungsbeginn." | 30 | agrees: `wim.scheitern-gesamtvorgang` `LatestWerktageAfter(11)` |
| Ende MSB 2.4.2 Nr. 1 | **Abmeldung** (MSB → NB) | "Spätester ÜT ist der 20. WT vor dem gewünschten Zuordnungsende. Bei Außerbetriebnahme der Messlokation (Stilllegung) gilt: Unverzüglich nach Außerbetriebnahme der Messlokation." In that case the gewünschte Zuordnungsende is "der Folgetag 00:00 des Geräteausbaudatums" (Hinweis, p. 32). | 31–32 | agrees: `ABMELDUNG_WT = 20`; its comment notes the Außerbetriebnahme exception |
| 2.4.2 Nr. 2 | **Antwort auf Abmeldung** (NB → MSB) | "spätester ÜT ist der 7. WT nach dem ÜT von Nr. 1." If the requested end breaks the 20-WT lead, the NB sets "das nächstmögliche Zuordnungsende unter Beachtung der Mindestvorlauffrist". | 32 | agrees: 55051 `EndOfWerktag(7)` |
| 2.4.2 Nr. 3 | Verpflichtungsanfrage (NB → gMSB) | "Frühester ÜT ist der 8. WT und spätester der 5. WT vor dem vorläufig bestätigten Zuordnungsende." | 34 | agrees: `wim.verpflichtungsanfrage` `WindowWerktageBefore{8, 5}` |
| 2.4.2 Nr. 4 | Antwort auf Verpflichtungsanfrage (gMSB → NB) | "spätester ÜT ist der 1. WT nach dem ÜT von Nr. 3." | 34 | agrees: 55168 `EndOfWerktag(1)` |
| 2.4.2 Nr. 5 | Weiterverpflichtung des MSB (NB → MSBA) | "spätester ÜT ist der 1. WT nach dem ÜT von Nr. 4." | 34–35 | **not modelled** (17002 appears only as the trigger of Nr. 6) |
| 2.4.2 Nr. 6 | Antwort auf Weiterverpflichtung (MSBA → NB) | "spätester ÜT ist der 1. WT nach dem ÜT von Nr. 5." | 35 | agrees: 17002 `EndOfWerktag(1)` |
| 2.4.2 Nr. 7 | Aufforderung zur Übernahme durch den gMSB (NB → gMSB) | "Unverzüglich, wenn kein MSB der Messlokation zugeordnet wäre." | 35 | no fixed number |
| Verpflichtung gMSB 2.5.2 Nr. 1/2 | ref Gerätewechsel / Geräteübernahme (gMSB) | "Spätester ÜT ist der 4. WT vor dem vorläufig bestätigten Zuordnungsende bzw. dem verschobenen Zuordnungsende gem. der Weiterverpflichtung des MSB." | 38 | agrees: `wim.gmsb-uebernahme-anstoss` `LatestWerktageBefore(4)` |
| **Geräteübernahme** 3.2.2 Nr. 1 | Anforderung Geräteübernahmeangebot (MSBN → MSBA) | "--" (requested date within the ±9 WT corridor, time 00:00) | 50 | see item 3 |
| 3.2.2 Nr. 2 | Geräteübernahmeangebot (MSBA → MSBN) | "spätester ÜT ist der 4. WT nach dem ÜT von Nr. 1." | 50 | agrees: 35001 `EndOfWerktag(4)` |
| 3.2.2 Nr. 3 | Bestellung (MSBN → MSBA) | "spätester ÜT ist der 3. WT nach dem ÜT von Nr. 2." | 50 | **not modelled** |
| 3.2.2 Nr. 4 | Bestellbestätigung (MSBA → MSBN) | "spätester ÜT ist der 2. WT nach dem ÜT von Nr. 3." | 50 | agrees: 17001 `EndOfWerktag(2)` |
| 3.2.2 Nr. 5 | Zählerstand zur Geräteübernahme (MSBA) | "spätester ÜT ist der 3. WT vor dem Ablauf des 28. T nach der Geräteübernahme." | 50 | **not modelled** |

"Old MSB's answer" in the brief corresponds to two rows: the MSBA's answer to the **Kündigung** (3 WT) and the MSBA's answer to a **Weiterverpflichtung** (1 WT). In the Beginn process the NB answers the MSBN; the MSBA is only informed (Nr. 3, "Parallel zu Nr. 2").

**Status:** verified.

## 5. GPKE Lieferende LF → NB: 06:00 on the 1st WT

GPKE Teil 2, Kap. 2.5.1.2 "SD: Lieferende von LF an NB", p. 56:

> Nr. 1 "Abmeldung einer Zuordnung des LF zur Marktlokation bzw. Tranche": "Bei EEG-Marktlokationen und Tranchen von EEG-Marktlokationen gilt: Unverzüglich nach Vorliegen des Abmeldegrundes, jedoch spätester ÜT liegt 1 Monat vor dem Zuordnungsende. Bei allen anderen Marktlokationen und Tranchen gilt: Unverzüglich nach Vorliegen des Abmeldegrundes, jedoch spätester ÜT ist der Tag vor dem letzten WT vor dem Zuordnungsende."
> Nr. 2 "Beendigung der Zuordnung des LF …" (NB confirms): "Unverzüglich, jedoch spätester ÜZ ist 06:00 Uhr des 1. WT nach dem ÜT von Nr. 1."
> Nr. 3 "Ablehnung der Abmeldung …" (NB rejects): "Unverzüglich, jedoch spätester ÜZ ist 06:00 Uhr des 1. WT nach dem ÜT von Nr. 1."

For EEG Marktlokationen, the Hinweis adds: "Das Zuordnungsende muss ein Monatserster sein."

**Status:** verified.
**mako-fristen:** `antwort.rs` `GPKE`, PID 55004 "Abmeldung (Lieferende von LF an NB)", `WerktagAt{werktage: 1, at: 06:00}`, source "SD Lieferende von LF an NB Prozessschritte 2/3". **Agrees.** It does not catalogue the LF's own Abmeldung lead time (Nr. 1); `abmeldung.rs` models only the NB → LF direction.

**Related, newly verified (GPKE T2 p. 62, "Lieferende von NB an LF"):** Nr. 2 "Antwort auf Ankündigung der Beendigung der Zuordnung" (LF): "spätester ÜZ ist 05:00 Uhr des 1. WT nach dem ÜT von Nr. 1". Nr. 3 "Beendigung der Zuordnung … aufgrund fehlender Antwort" (NB): "frühester ÜZ ist 05:00 Uhr und spätester 06:00 Uhr des 1. WT nach dem ÜT von Nr. 1". Nr. 1 for non-EEG: "spätester ÜT ist der Tag vor dem letzten WT vor dem Zuordnungsende", and for EEG: "1 Monat vor dem Zuordnungsende". mako-fristen agrees (55007 `at(5)`; `abmeldung.rs` "Tag vor dem letzten WT" / 1 Monat).

## 6. GPKE Lieferbeginn: Anmeldung lead time and reply times

GPKE Teil 2, Kap. 2.1.2 "SD: Lieferbeginn" (diagram p. 17, table pp. 18–24).

Nr. 1 "Anmeldung einer Zuordnung des LFN zur Marktlokation bzw. Tranche", p. 18:
> "Bei EEG-Marktlokationen und Tranchen von EEG-Marktlokationen gilt: Unverzüglich nach Vorliegen des Anmeldegrundes, jedoch unter Einhaltung der in der obigen Tabelle „Fristen für die Anmeldung (Prozessschritt 1) bei EEG-Marktlokationen und Tranchen von EEG-Marktlokationen" genannten Fristen. Bei allen anderen Marktlokationen und Tranchen gilt: Unverzüglich nach Vorliegen des Anmeldegrundes, jedoch spätester ÜT ist der Tag vor dem letzten WT vor dem Zuordnungsbeginn."

Reply times:

| Nr. | Step | Frist (quote) | Page |
|---|---|---|---|
| 2 | Information über existierende Zuordnung (NB → LFN) | "Unverzüglich, jedoch spätester ÜZ ist 07:00 Uhr des 1. WT nach dem ÜT von Nr. 1." | 20 |
| 3 | Anfrage zur Beendigung der Zuordnung des LFA (NB → LFA) | "Parallel zu Nr. 2." | 20 |
| 4 | Antwort auf Anfrage zur Beendigung der Zuordnung des LFA (LFA → NB) | "Unverzüglich, jedoch spätester ÜZ ist 09:00 Uhr des 1. WT nach dem ÜT von Nr. 1." Hinweis: "Verstreicht die Frist, ohne dass eine Antwort beim NB eingeht, gilt dies als Bestätigung nach Fall a)." | 20–22 |
| 5 | Zuordnung des LFN (NB → LFN) | "Unverzüglich, jedoch spätester ÜZ ist 11:00 Uhr des 1. WT nach dem ÜT von Nr. 1." | 22 |
| 6 | Ablehnung der Anmeldung (NB → LFN) | "Unverzüglich, jedoch spätester ÜZ ist 11:00 Uhr des 1. WT nach dem ÜT von Nr. 1." | 22 |
| 10 | Beendigung der Zuordnung des LFA (NB → LFA) | "Unverzüglich nach dem ÜZ von Nr. 5, jedoch spätester ÜZ ist 12:00 Uhr des 1. WT nach dem ÜT von Nr. 1." | 23 |

All clock times are anchored on the **ÜT of Nr. 1**, not on the previous step. A LFA's self-chosen earlier Zuordnungsende (Fall b) "muss mindestens 1 WT nach dem ÜT der Anmeldung liegen" (p. 21).

**Status:** verified.
**mako-fristen:** agrees on 09:00 (55010, LFA) and 11:00 (55001/55077, NB). It does not model 07:00 (Nr. 2) or 12:00 (Nr. 10); these are NB-initiated messages, not answers to an inbound PID, so its PID-keyed answer table has no slot for them. It also has no `vorlauf` row for the LFN Anmeldung lead time. Its `TagVorDemLetztenWerktagVor` shape is used only for the NB → LF Lieferende. That shape computes `sub_werktage(anchor, 1)` and then takes the previous calendar day, which matches the GPKE wording and the earlier note's worked examples.

## 7. Werktag definition

GPKE Teil 1, Kap. 7 "Fristenberechnung", p. 27:
> "**Werktag (WT):** darunter sind alle Tage zu verstehen, die kein Samstag, Sonntag oder gesetzlicher Feiertag sind. Wenn in einem Bundesland ein Tag als Feiertag ausgewiesen wird, gilt dieser Tag bundesweit als Feiertag. Der 24.12. und der 31.12. eines jeden Jahres gelten als Feiertage."
> "**Tag (T):** dies beinhaltet sämtliche Werktage, Samstage, Sonntage und gesetzliche Feiertage."

The same page defines Zuordnungsbeginn and Zuordnungsende as "immer 00:00 Uhr eines Tages". The ÜT and ÜZ come from the AS4-Zustellquittung (or the API response), and "Für die Fristenberechnung ist der Tag nur anwendbar, sofern es sich um eine positive Zustellquittung bzw. Response-Nachricht handelt."

WiM Teil 1 glossary, p. 11 (WT) and p. 10 (T), uses the same wording: "Werktag; darunter sind alle Tage zu verstehen, die kein Samstag, Sonntag oder gesetzlicher Feiertag sind. Wenn in einem Bundesland ein Tag als Feiertag ausgewiesen wird, gilt dieser Tag bundesweit als Feiertag. Der 24.12. und der 31.12. eines jeden Jahres gelten als Feiertage."

**Status:** verified.

**How mako-fristen implements it** (`src/lib.rs`):
- `is_werktag(date, HolidayCalendar::BdewMaKo)` returns false for Saturday and Sunday first, then for `is_bdew_mako_holiday(date)`. `BdewMaKo` is the only calendar variant.
- The holiday list is **hard-coded**, not loaded from a BDEW file. Easter comes from the Anonymous Gregorian algorithm, so there is no table and no year limit.
  - Fixed dates: 01.01, **06.01** Heilige Drei Könige (BW, BY, ST), **08.03** Internationaler Frauentag (BE, MV), 01.05, **15.08** Mariä Himmelfahrt (BY, SL), **20.09** Weltkindertag (TH), 03.10, **31.10** Reformationstag, **01.11** Allerheiligen, **24.12**, 25.12, 26.12, **31.12**.
  - **Buß- und Bettag** (SN): the last Wednesday before 23 November.
  - Easter offsets: Karfreitag (−2), Ostermontag (+1), Christi Himmelfahrt (+39), Pfingstsonntag (+49), Pfingstmontag (+50), **Fronleichnam** (+60).
  - Deliberately excluded: the Augsburger Friedensfest (08.08). Its comment says that holiday is set by a city, not a Bundesland, "and the published Feiertagskalender omits it".
- The code comment quotes the GPKE Teil 1 passage above. **Agrees** with the definition.

The holiday set applies to all years. For example, Frauentag was a holiday in BE from 2019 and in MV from 2023, and Weltkindertag in TH from 2019. This only matters for historical dates **(interpretation)**.

---

## Implications for `calc_deadline`

Two kinds of output:
- **Day-granular** ("spätester **ÜT** ist …"): every WiM rule and the GPKE lead times. The result is a date, and the message must be received by the end of that day.
- **Clock instant** ("spätester **ÜZ** ist HH:MM Uhr des 1. WT nach dem ÜT"): the GPKE reply times. The result is a date and time in Europe/Berlin.

Counting rule: "n-th WT before/after X" = step one calendar day at a time from X (X excluded), counting only Werktage, until the n-th. This matches mako-fristen's `sub_werktage` / `add_werktage`. A rule like "the day before the last WT before X" may land on a non-WT, because "Tag" is any calendar day.

Shape names follow mako-fristen, so a later cross-check is easy.

| key | process / step | anchor | shape | output | source |
|---|---|---|---|---|---|
| `wim.anmeldung` | WiM Beginn Nr. 1, Anmeldung MSBN → NB | requested Zuordnungsbeginn | `LatestWerktageBefore(15)` | latest ÜT | WiM T1 p. 23 |
| `wim.anmeldung.erstmalig` | same, erstmalige Einrichtung | requested Zuordnungsbeginn | `LatestWerktageBefore(7)` | latest ÜT | WiM T1 p. 24 |
| `wim.anmeldung.antwort` | Beginn Nr. 2, NB answer | ÜT of the Anmeldung | `LatestWerktageAfter(5)` | latest ÜT | p. 24 |
| `wim.korridor` | Beginn Nr. 5/6, takeover/change date | **confirmed** Zuordnungsbeginn | `Korridor(9)` (inclusive) | earliest and latest allowed date | pp. 26–27, 50 |
| `wim.gesamtvorgang` | Beginn Nr. 7, Mitteilung über Gesamtvorgang | confirmed Zuordnungsbeginn | `LatestWerktageAfter(10)` | latest ÜT | p. 28 |
| `wim.gesamtvorgang.antwort` | Beginn Nr. 8, NB answer | ÜT of Nr. 7 | `LatestWerktageAfter(1)` | latest ÜT | p. 28 |
| `wim.scheitern` | Beginn Nr. 16, NB reports failure | confirmed Zuordnungsbeginn | `LatestWerktageAfter(11)` | latest ÜT | p. 30 |
| `wim.kuendigung.antwort` | Kündigung Nr. 2, MSBA answer | ÜT of the Kündigung | `LatestWerktageAfter(3)` | latest ÜT | p. 20 |
| `wim.abmeldung` | Ende Nr. 1, Abmeldung MSB → NB (not for Außerbetriebnahme) | requested Zuordnungsende | `LatestWerktageBefore(20)` | latest ÜT | p. 31 |
| `wim.abmeldung.antwort` | Ende Nr. 2, NB answer | ÜT of the Abmeldung | `LatestWerktageAfter(7)` | latest ÜT | p. 32 |
| `wim.verpflichtungsanfrage` | Ende Nr. 3, NB → gMSB | provisionally confirmed Zuordnungsende | `WindowWerktageBefore{earliest: 8, latest: 5}` | earliest and latest ÜT | p. 34 |
| `wim.verpflichtungsanfrage.antwort` | Ende Nr. 4 / 5 / 6 | ÜT of the previous step | `LatestWerktageAfter(1)` | latest ÜT | pp. 34–35 |
| `wim.geraeteuebernahme.angebot` | Geräteübernahme Nr. 2 | ÜT of Nr. 1 | `LatestWerktageAfter(4)` | latest ÜT | p. 50 |
| `wim.geraeteuebernahme.bestellung` | Nr. 3 | ÜT of Nr. 2 | `LatestWerktageAfter(3)` | latest ÜT | p. 50 |
| `wim.geraeteuebernahme.bestaetigung` | Nr. 4 | ÜT of Nr. 3 | `LatestWerktageAfter(2)` | latest ÜT | p. 50 |
| `gpke.anmeldung` | Lieferbeginn Nr. 1 (non-EEG) | Zuordnungsbeginn | `TagVorDemLetztenWerktagVor` | latest ÜT | GPKE T2 p. 18 |
| `gpke.lieferbeginn.info_lfn` | Lieferbeginn Nr. 2 | ÜT of Nr. 1 | `WerktagAt{1, 07:00}` | latest ÜZ | p. 20 |
| `gpke.lieferbeginn.antwort_lfa` | Lieferbeginn Nr. 4 (silence = confirmation) | ÜT of Nr. 1 | `WerktagAt{1, 09:00}` | latest ÜZ | pp. 20–21 |
| `gpke.lieferbeginn.antwort_nb` | Lieferbeginn Nr. 5/6 | ÜT of Nr. 1 | `WerktagAt{1, 11:00}` | latest ÜZ | p. 22 |
| `gpke.lieferbeginn.ende_lfa` | Lieferbeginn Nr. 10 | ÜT of Nr. 1 | `WerktagAt{1, 12:00}` | latest ÜZ | p. 23 |
| `gpke.abmeldung` | Lieferende LF → NB Nr. 1 (non-EEG) | Zuordnungsende | `TagVorDemLetztenWerktagVor` | latest ÜT | p. 56 |
| `gpke.abmeldung.antwort_nb` | Lieferende LF → NB Nr. 2/3 | ÜT of Nr. 1 | `WerktagAt{1, 06:00}` | latest ÜZ | p. 56 |
| `gpke.lieferende_nb.antwort_lf` | Lieferende NB → LF Nr. 2 | ÜT of Nr. 1 | `WerktagAt{1, 05:00}` | latest ÜZ | p. 62 |

Leave out of the MVP, and have the tool say "not covered" when asked: the EEG variants (1 month / table on GPKE T2 p. 15), Neuanlage (00:00 of the 61st WT), Ersatz-/Grundversorgung (13:00 / 15:00), the Außerbetriebnahme case of the WiM Abmeldung, the 28-T Zählerstand rule and the gMSB corridor anchored on the Zuordnungsende.

Werktag function: Sat/Sun → not a WT. Otherwise use the holiday set from section 7: fixed dates 01.01, 06.01, 08.03, 01.05, 15.08, 20.09, 03.10, 31.10, 01.11, 24.12, 25.12, 26.12, 31.12; Buß- und Bettag; Easter −2, +1, +39, +50, +60. (+49 is always a Sunday, so it never matters.)

**Test cases (interpretation: my own calculation with the rules above, Python cross-check):**
- `wim.anmeldung`, Zuordnungsbeginn Tue 01.12.2026 → latest ÜT **Mon 09.11.2026** (Buß- und Bettag, Wed 18.11.2026, is skipped). Erstmalig (7 WT) → **Fri 20.11.2026**.
- `wim.abmeldung`, Zuordnungsende Tue 01.12.2026 → latest ÜT **Mon 02.11.2026**.
- `wim.korridor`, confirmed Zuordnungsbeginn Fri 01.01.2027 → **Wed 16.12.2026 … Fri 15.01.2027**. This crosses 24/25/26/31.12 and 06.01.
- `gpke.anmeldung`, Zuordnungsbeginn Fri 01.01.2027 → last WT before = Wed 30.12.2026 → latest ÜT **Tue 29.12.2026**.
- `wim.anmeldung.antwort`, ÜT Wed 23.12.2026 → 5th WT after = **Tue 05.01.2027**.
- `gpke.lieferbeginn.antwort_nb`, ÜT Tue 17.11.2026 → **Thu 19.11.2026 11:00** (18.11 is Buß- und Bettag).

---

## Open points

1. **Is mako-fristen's hard-coded holiday list the same as the official BDEW "Feiertagskalender"?** The list matches the GPKE definition applied to current Landesfeiertage. I could not check it against the published BDEW calendar, because that file is not in the local sources.
2. **"Unverzüglich, jedoch spätester …"**: the rule table encodes only the "spätester" bound. "Unverzüglich" (without undue delay) has no number, and the tool should say so.
3. **GPKE EEG Anmeldung table** ("Fristen für die Anmeldung … bei EEG-Marktlokationen", GPKE T2 p. 15) was not re-read visually. It is out of MVP scope.
4. **WiM Kap. 2.5.2** was rendered only on p. 38 (Nr. 1/2). Its later rows and the other WiM use cases (Gerätewechsel 3.1.2, Messlokationsänderung 3.3, Ersteinbau 3.4/3.5) were not checked.
5. **ÜT/ÜZ only count with a positive AS4-Zustellquittung** (GPKE T1 p. 27). The tool takes the ÜT as input and cannot check this; the UI should say so.
6. mako-fristen gaps (not conflicts): GPKE 07:00 (Lieferbeginn Nr. 2), 12:00 (Nr. 10), the GPKE LF Anmeldung/Abmeldung lead time, WiM Ende Nr. 5 (1 WT), Geräteübernahme Nr. 3 (3 WT) and Nr. 5 (28 T), and the gMSB corridor anchored on the Zuordnungsende.
