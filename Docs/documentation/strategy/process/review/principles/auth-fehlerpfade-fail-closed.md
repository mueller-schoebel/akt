---
slug: auth-fehlerpfade-fail-closed
status: observed
---
# Auth-Fehlerpfade sind fail-closed: Credentials werden gelöscht und Identität wird gebunden geprüft

**Warum besser:** Wenn ein Logout- oder Refresh-Fehler Cookies stehen lässt oder ein Header die CSRF-Prüfung aushebelt, bleibt eine Sitzung still gültig (Re-Login beim Reload, fremde Sitzung widerrufbar). Fail-closed macht den Zustand von Client und Server auch im Fehlerfall konsistent.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-10-15 · 293854c6 (PR #578, AT-285) · Logout-Fehler ließ HttpOnly-Cookies stehen, UI meldete trotzdem abgemeldet; jetzt werden Cookies immer gelöscht und der Fehler sichtbar gemacht. · discovery
- 2026-10-15 · 293854c6 (PR #578, AT-285) · CSRF wurde bei vorhandenem Authorization-Header übersprungen und access-token-sub nicht mit Cookie-sub verglichen; jetzt Pflicht-CSRF und Subject-Vergleich. · discovery
- 2026-10-15 · 293854c6 (PR #578, AT-285) · 401 von /refresh ließ veraltete Refresh-/CSRF-Cookies stehen; jetzt werden sie gelöscht, damit der Client nicht in Endlosversuche läuft. · discovery
- 2026-10-29 · PR #800 (AT-353) · `set_user_permissions` übersprang die Rechteprüfung, wenn kein `actor` übergeben wurde; jetzt ist `actor` Pflicht-Keyword-Argument und ein Nicht-Admin-Akteur wird mit `auth.admin_required` abgewiesen, der Eskalations-Guard selbst entfiel mit dem delegierbaren Nutzerverwaltungsrecht (`test_actor_is_required`, `test_rejects_non_admin_actor`). · discovery
