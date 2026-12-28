---
slug: rechteverwaltung-nur-strikt-unterhalb
status: observed
---
# Wer Rechte verwaltet, erreicht nur strikt geringer Berechtigte, nie Gleichrangige

**Warum besser:** Darf ein Verwalter Konten mit gleichen Rechten ändern (Passwort, E-Mail, Deaktivierung, Rechte), können sich zwei Gleichrangige gegenseitig übernehmen, und ein selbst angelegter Klon mit Verwaltungsrecht hebelt das Verbot der Selbstbearbeitung aus. Erst eine strikte Ordnung (Verwaltungsrechte vergibt und verwaltet nur die nächsthöhere Stufe) macht Eskalation über Umwege unmöglich.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-10-29 · PR #800 (AT-353) · Ein Nicht-Admin mit `users:write` konnte einen Peer mit gleichen Rechten oder einen selbst angelegten Klon übernehmen; erledigt durch den Verzicht auf das delegierbare Nutzerverwaltungsrecht (Owner-Entscheidung 2026-10-29): Nutzerverwaltung ist nur für Admins, auch mit allen Feature-Rechten gibt es 403 (`user_management_admin_only_test.py`). · discovery
