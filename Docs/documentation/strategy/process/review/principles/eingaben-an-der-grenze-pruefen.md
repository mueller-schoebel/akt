---
slug: eingaben-an-der-grenze-pruefen
status: observed
---
# Eingaben werden an der Schnittstelle auf Form und Wertebereich geprüft

**Warum besser:** Ungeprüfte Werte erzeugen Serverfehler, unsinnige Zustände oder unbeabsichtigte Änderungen. Wer an der Grenze ablehnt, was Form oder Bereich nicht erfüllt, hält gespeicherte Daten gültig und gibt Aufrufern eine klare Antwort; eine fehlende Angabe bedeutet nie stillschweigend „zurücksetzen“.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-12-28 · PR #142 · Ein serverseitig begrenzter Wertebereich verhindert unsinnige Werte, und die Oberfläche zeigt den gespeicherten Stand (Korrektur im PR vorgesehen) · discovery
- 2026-12-28 · PR #142 · Eine Anfrage mit falscher Form oder ohne Inhalt wird abgelehnt, ohne Serverfehler und ohne Zustandsänderung (Korrektur im PR vorgesehen) · discovery
