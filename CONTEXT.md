# MaKo Copilot

An assistant for clerks who run German electricity market communication (Marktkommunikation) at metering point operators and network operators. It explains processes, deadlines, messages and rejections, citing the official rules.

The canonical terms are the German industry terms, because the users and the sources use them. English glosses are given for readers.

## People and roles

**MaKo-Sachbearbeiter** (MaKo clerk):
A person at an MSB or NB who handles market-communication cases day to day. The primary user.
_Avoid_: operator, agent, user (when the role is meant)

**MSB** (Messstellenbetreiber, metering point operator):
The market role that installs and operates meters and sends meter readings.
_Avoid_: meter operator, metering company

**NB** (Netzbetreiber, network operator):
The market role that runs the distribution grid and assigns suppliers and MSBs to locations.
_Avoid_: DSO, grid company (in user-facing text)

**LF** (Lieferant, supplier):
The market role that supplies energy to a location. **LFN** is the new supplier and **LFA** the old supplier in a switch.
_Avoid_: retailer, provider

**MSBN** (neuer Messstellenbetreiber):
The incoming MSB in a metering-operator change.

## Locations and identifiers

**MaLo** (Marktlokation, market location):
The point where energy is supplied or fed in and billed. It is identified by a MaLo-ID.
_Avoid_: market location, meter point

**MaLo-ID**:
The 11-digit identifier of a MaLo, ending in a check digit defined by BDEW.

**MeLo** (Messlokation, metering location):
The point where energy is measured by one or more meters. It is identified by a 33-character MeLo-ID.
_Avoid_: Zählpunkt (older term), metering point

**NeLo** (Netzlokation, network location):
A location for network-side objects. It is identified by an 11-character ID with the same check-digit scheme as the MaLo-ID.

## Rules and documents

**Festlegung** (BNetzA determination):
A binding ruling by the Bundesnetzagentur that sets market processes and deadlines, identified by a case number such as BK6-24-174.
_Avoid_: regulation, decree

**GPKE**:
The Festlegung on business processes for supplying customers with electricity, covering supplier start, supplier end and supplier switch.

**WiM**:
The Festlegung on business processes for metering, covering the change of MSB.

**MaBiS**:
The Festlegung on balancing (Bilanzierung) processes for electricity.

**MsbG** (Messstellenbetriebsgesetz):
The federal law governing metering point operation.

**EDI@Energy**:
The body of message-format documents for German energy market communication, published by BDEW.

**MIG** (Message Implementation Guide):
The EDI@Energy document that defines the structure of a message type: segments, elements and code lists.

**AHB** (Anwendungshandbuch, application handbook):
The EDI@Energy document that defines which segments and values are required for each use case of a message type.

**Prüfidentifikator** (check identifier):
A five-digit number that names one use case of a message type in the AHB, e.g. 55001 for a registration.
_Avoid_: Prüfi (fine in speech, not in docs), use-case ID

**Formatversion** (format release):
The set of MIG and AHB versions valid from a given date (e.g. 01.10.2026). Industry shorthand like "FV2510" is unofficial.
_Avoid_: release, version (unqualified)

## Messages

**Nachricht** (message):
One EDIFACT interchange unit sent between market roles, of a given message type.

**UTILMD**:
The message type for master data and process steps such as registration, deregistration and assignment.

**MSCONS**:
The message type for metered values and consumption data.

**APERAK**:
The message type that rejects a received message on application grounds, carrying an APERAK error code.

**CONTRL**:
The message type that acknowledges or rejects a received message on syntax grounds.

**Segment**:
One tagged record in an EDIFACT message, such as `UNH`, `BGM` or `DTM`.

**APERAK-Fehlercode** (APERAK error code):
A code in the range Z10–Z44, defined in the APERAK AHB, that states why a message was rejected.
_Avoid_: E-Code (the E_xxxx codes are decision-tree IDs, not APERAK error codes)

**Entscheidungsbaum-ID** (decision-tree ID):
An identifier of the form E_xxxx from the EDI@Energy decision-tree document, naming a check that leads to a rejection.

## Processes and deadlines

**Lieferbeginn** (supplier start):
The GPKE process in which an LF registers to start supplying a MaLo.

**Lieferende** (supplier end):
The GPKE process that ends an LF's assignment to a MaLo.

**Lieferantenwechsel** (supplier switch):
A Lieferbeginn by an LFN together with the matching Lieferende of the LFA. It has to be technically completed within 24 hours on any Werktag (since 06.06.2025).

**Anmeldung / Abmeldung** (registration / deregistration):
The UTILMD process step in which a market role asks the NB to start or end its assignment to a location.

**Kündigung** (termination):
The process step in which an LFN terminates the customer's contract with the LFA on the customer's behalf.

**Messstellenbetreiberwechsel** (MSB change):
The WiM process in which an MSBN takes over the metering of a MeLo.

**Zuordnungsbeginn / Zuordnungsende** (start / end of assignment):
The date from which, or until which, a market role is assigned to a location. Always 00:00 German time.

**Werktag (WT)** (MaKo working day):
A day that is not a Saturday, Sunday, 24.12., 31.12., or a public holiday in any Bundesland.
_Avoid_: business day, working day (unqualified)

**Tag (T)** (calendar day):
Any day, including weekends and holidays.

**ÜT / ÜZ** (Übertragungstag / Übertragungszeitpunkt):
The day (ÜT) or exact time (ÜZ) a transfer file is received, taken from the delivery receipt. Deadlines are measured against it.
_Avoid_: send date

**Frist** (deadline):
The latest ÜT or ÜZ by which a process step must be received, as set by a Festlegung.

**Realisierungskorridor** (implementation corridor):
The window of ±9 WT around the confirmed Zuordnungsbeginn in which a device takeover or change must happen in an MSB change.

## Knowledge base

**Quelle** (source):
One document in the knowledge base, with its origin, version and licence recorded.
_Avoid_: file, doc

**Fundstelle** (citation):
A pointer from an answer to a specific passage of a Quelle (document, section, page).
_Avoid_: reference (ambiguous with EDIFACT RFF)
