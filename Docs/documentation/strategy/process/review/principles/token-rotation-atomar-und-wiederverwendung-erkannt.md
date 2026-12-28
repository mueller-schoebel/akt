---
slug: token-rotation-atomar-und-wiederverwendung-erkannt
status: observed
---
# Token-Rotation ist atomar, und Wiederverwendung rotierter Tokens wird erkannt

**Warum besser:** Wird das alte Token vor dem Ausstellen der neuen revoziert und committet, verliert der Nutzer bei einem Fehler dazwischen die Sitzung; ohne Erkennung/Log der Wiederverwendung bleiben gestohlene Tokens unbemerkt. Seit AT-326 abgedeckt: Widerruf der Token-Familie bei Wiederverwendung (`fid`-Claim, Marker-Zeile in `token_blacklist`, Toleranzfenster für Mehr-Tab-Races) und absolute Sitzungsdauer (`auth_time`, `AUTH_SESSION_MAX_AGE`); Tests in `token_family_routes_test.py`. Noch nicht gegatet.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-10-15 · 293854c6 (PR #578, AT-285) · Altes Token wurde vor dem Minten der neuen revoziert und committet; jetzt wird zuerst das neue Paar erzeugt. · discovery
- 2026-10-15 · 293854c6 (PR #578, AT-285) · Wiederverwendung eines rotierten Refresh-Tokens wurde nicht geloggt (Konstante LOG_EVENT_JWT_REFRESH_REUSE ungenutzt); jetzt geloggt, auch im Race-Pfad. Absolutes Sitzungslimit und Familien-Widerruf bleiben offen. · discovery
- 2026-12-07 · PR #1037 · Client beendete bei 401 token_revoked mit behaltenem, unverändertem Cookie die lebende Session (Rennen ohne Web Locks) und konnte per Logout-POST die Familie widerrufen; jetzt entscheidet der Client nach Cookie-Zustand (transient vs. tot) und sendet ein abgelehntes Cookie nicht erneut. · discovery
