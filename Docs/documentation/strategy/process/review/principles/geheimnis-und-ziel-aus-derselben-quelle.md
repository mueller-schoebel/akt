---
slug: geheimnis-und-ziel-aus-derselben-quelle
status: observed
---
# Ein Geheimnis geht nur an ein Ziel, das aus derselben vertrauenswürdigen Quelle stammt

**Warum besser:** Stammt der Schlüssel aus einer geschützten Datei, das Ziel aber aus einer veralteten oder fremden Umgebungsvariable, wird das Geheimnis an einen Host gesendet, den niemand bewusst gewählt hat. Gleiche Quelle für beides macht die Zuordnung eindeutig; eine gemischte Konfiguration bricht stattdessen ab.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-12-05 · PR #981 · Der Broker-Client füllte die fehlende Variable aus der Datei auf, sodass eine veraltete `AUDIT_BROKER_URL` den Dateischlüssel an einen fremden Host hätte senden können; nach dem Fix sind URL und Schlüssel aus derselben Quelle Pflicht, eine gemischte Konfiguration endet mit Exit 2 ohne Request (`get_audit_token.py`, Tests in `get_audit_token_test.py`). · discovery
