---
slug: sicherheitszweige-getestet
status: observed
---
# Jeder sicherheitsrelevante Zweig und jeder nebenläufige Pfad hat einen Test

**Warum besser:** Ungetestete Zweige (Race, SuperAdmin, abgelaufenes Token, fehlendes CSRF, Max-Age, Cross-Tab-Lock, Retry bei 401) regressieren unbemerkt, und gerade dort liegen die Sicherheitsgarantien.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-10-15 · 293854c6 (PR #578, AT-285) · Tests für Race, SuperAdmin, abgelaufenes Token, fehlendes CSRF und Max-Age fehlten; ergänzt. · discovery
- 2026-10-15 · 293854c6 (PR #578, AT-285) · Cross-Tab-Lock-Pfad ungetestet und kein Retry bei 401 von /refresh; Retry eingebaut und getestet. · discovery
- 2026-12-05 · PR #981 · Sicherheitszweige der Env-Datei-Prüfung waren nicht abgedeckt (Modus 0400/0610/0660/0666, Symlink-Schleife, FIFO, beschreibbares Elternverzeichnis, gemischte Quellen, kein `/tmp/pwned` nach Parsing); Tests ergänzt (`get_audit_token_test.py`). · discovery
- 2026-12-07 · PR #1037 · Retry-Pfad mit rotiertem Cookie war nur für token_revoked getestet, nicht für csrf_invalid; Test über beide Codes parametrisiert. · discovery
- 2026-12-07 · PR #1037 · Zusammenspiel Interceptor/AuthContext bei „Refresh 401, Cookie unverändert“ und parallele Aufrufer waren ungetestet (Fehler steckte auf dem AuthContext-Pfad); Tests ergänzt. · discovery
- 2026-12-09 · PR #1075 (#1069) · Der Zweig „Kunden-Token im Admin-Cookie“ (ohne `family_id`) und der Admin-Login mit deaktiviertem Konto und richtigem Passwort hatten keinen Test; Tests über `/api/auth/refresh` und den Login ergänzt. · discovery
- 2026-12-09 · PR #1092 (#1084) · Der Test für den defekten Logger deckte nur `_write` ab, nicht die Zählung vor dem Logging; Test mit kaputter Zählung ergänzt. · discovery
