---
slug: pruefung-und-schreiben-atomar
status: observed
---
# Berechtigungsprüfung und davon abhängiger Schreibzugriff laufen atomar

**Warum besser:** Liegt zwischen Prüfung und Schreiben ein ungesperrtes Fenster, kann ein paralleler Widerruf der Rechte des Akteurs durchrutschen, und die Änderung wird mit bereits entzogenen Rechten ausgeführt. Sperren der geprüften Zeilen (oder erneutes Prüfen in derselben Transaktion) macht das Ergebnis unabhängig von der Reihenfolge paralleler Requests.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-10-29 · PR #800 (AT-353) · Der Eskalations-Guard für Nicht-Admin-Verwalter las die Rechte des Akteurs ungesperrt, ein paralleler Widerruf konnte zwischen Prüfung und Schreiben durchrutschen; zwischenzeitlich mit `SELECT … FOR UPDATE` geschlossen, endgültig erledigt durch den Verzicht auf das delegierbare Nutzerverwaltungsrecht (Owner-Entscheidung 2026-10-29), Nutzerverwaltung prüft nur noch die Admin-Rolle. · discovery
- 2026-12-05 · PR #981 · Der Audit-Token-Client prüfte Modus und Besitzer der Datei, aber weder das Elternverzeichnis noch band er das Öffnen an die geprüfte Stelle; nach dem Fix wird die Datei relativ zum geprüften Verzeichnis-Handle geöffnet und das Verzeichnis muss dem Nutzer gehören und darf nicht gruppen-/weltbeschreibbar sein (`get_audit_token.py`). · discovery
- 2026-12-28 · PR #135 · Wird die Berechtigung des Akteurs unter derselben Sperre geprüft, unter der geschrieben wird, gilt für jeden Schreibpfad der aktuelle Stand · discovery
- 2026-12-28 · PR #135 · Auch Änderungen am eigenen Datensatz entscheiden auf dem gesperrten Stand, damit parallele Requests sich nicht überholen · discovery
