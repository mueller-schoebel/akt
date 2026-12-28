---
slug: externe-werte-vor-ausgabe-validieren
status: observed
---
# Werte von außen werden geprüft, bevor sie in Logs oder Ausgaben gelangen

**Warum besser:** Ein ungeprüfter String aus Header oder Proxy (z. B. `remote_addr` hinter einem fehlkonfigurierten Proxy) kann Steuerzeichen oder Fremdtext in Logzeilen tragen (Log-Injection) und macht Logs für Auswertungen unzuverlässig. Eine Prüfung mit leerem Ergebnis bei ungültigem Wert hält Felder maschinenlesbar.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-12-09 · PR #1075 (#1069) · `client_ip` wurde ungeprüft aus `request.remote_addr` geloggt; jetzt per `ipaddress` validiert, sonst leer, mit Test. · discovery
