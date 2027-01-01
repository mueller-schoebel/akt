---
slug: ein-fehler-stoppt-nicht-die-uebrigen
status: observed
---
# Ein Fehler bei einem Eintrag stoppt die Verarbeitung der übrigen nicht

**Warum besser:** Bricht eine Schleife beim ersten Fehler ab, bleiben alle folgenden Einträge unbearbeitet, und derselbe Eintrag blockiert auch jeden späteren Lauf. Der Fehler wird protokolliert, die übrigen werden trotzdem verarbeitet.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-12-29 · PR #190 · Eine nicht löschbare IP-Datei beendete die Löschung aller übrigen; jetzt wird der Fehler protokolliert und weitergelöscht. · discovery
