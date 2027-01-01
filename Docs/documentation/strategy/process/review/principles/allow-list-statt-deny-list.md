---
slug: allow-list-statt-deny-list
status: observed
---
# Berechtigungen, Protokollfelder und Datenausgaben erlauben explizit Bekanntes, statt Bekanntes zu verbieten

**Warum besser:** Eine Deny-Liste lässt jeden später hinzugefügten Wert (neue Rolle, neues Recht) stillschweigend durch; eine Allow-Liste macht Neues standardmäßig unerlaubt, bis es bewusst freigegeben wird. Unbekannte Werte werden zudem für alle Akteure abgewiesen statt gespeichert. Für Protokolle und Datenausgaben gilt dasselbe: Nur ausdrücklich genannte Felder werden geschrieben oder ausgegeben, sonst landet ein unbekanntes Feld mit personenbezogenen Daten unbemerkt darin.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-10-29 · PR #800 (AT-353) · Die Rollenprüfung für Nicht-Admin-Verwalter verbot nur `admin`; der Nicht-Admin-Teil entfiel mit dem Verzicht auf das delegierbare Nutzerverwaltungsrecht (Owner-Entscheidung 2026-10-29), geblieben ist die Allow-Liste für Admins: nur Rollen aus `USER_ROLES`, vorher getrimmt, sonst `user.invalid_role` (`user_role_guard.py`, `TestRoleAllowList` in `user_management_admin_only_test.py`). · discovery
- 2026-12-05 · PR #981 · Die Broker-URL wurde nur auf https/localhost geprüft, eine URL mit Userinfo (`https://user:pass@host`) ging durch; nach dem Fix werden URLs mit Zugangsdaten abgewiesen (`get_audit_token.py`). · discovery
- 2026-12-29 · PR #190 · Das Container-Log löschte nur bekannte Header, eine Adresse in einem unbekannten Header blieb stehen; jetzt entfallen alle Header, nur der User-Agent kommt zurück. · discovery
