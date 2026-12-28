---
slug: beobachtbarkeit-bricht-nie-die-fachoperation
status: observed
---
# Ein Ereignis wird erst nach dem Erfolg geschrieben, und ein Logging-Fehler ändert nie die Antwort

**Warum besser:** Ein Sicherheitsereignis beschreibt, was passiert ist. Steht es vor der Token-Ausstellung im Log, löst ein späterer Fehler einen falschen Alarm und eine falsche Spur aus. Wirft schon die Aufbereitung der Log-Felder, wird aus einer bereits committeten Aktion ein 500, und Clients wiederholen sie oder halten sie für gescheitert.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-12-09 · PR #1075 (#1069) · `auth.login_succeeded` wurde vor `generate_tokens` geschrieben und die Feldaufbereitung der Logging-Aufrufe war im Request-Pfad nicht abgesichert; Ereignis jetzt nach dem Erfolg, Aufrufe über `emit_safely`, Tests mit fehlgeschlagener Token-Erzeugung und defektem Logger. · discovery
- 2026-12-09 · PR #1092 (#1084) · `record_count` wurde im Route-Code vor `emit_safely` berechnet; ein Fehler dort hätte einen fertigen Export zum 500 gemacht. Zählung läuft jetzt als Callable innerhalb von `emit_safely`, Test mit defekter Zählung. · discovery
