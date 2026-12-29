---
slug: konflikt-beim-schreiben-liefert-fachliche-antwort
status: observed
---
# Ein Konflikt beim Schreiben liefert dieselbe fachliche Antwort wie die Vorprüfung

**Warum besser:** Eine Vorprüfung kann von einem parallelen Request überholt werden; verbindlich ist erst die Datenbank. Wird ihre Ablehnung auf das fachliche Ergebnis abgebildet, sehen Aufrufer statt eines Serverfehlers eine verständliche, stabile Antwort.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-12-28 · PR #135 · Eine erst beim Commit erkannte Eindeutigkeitsverletzung ergibt dieselbe Konfliktantwort wie die Vorprüfung · discovery
- 2026-12-28 · PR #142 · Gleichzeitiges erstmaliges Anlegen eines Datensatzes endet für beide Aufrufer in einem definierten Ergebnis (Korrektur im PR vorgesehen) · discovery
