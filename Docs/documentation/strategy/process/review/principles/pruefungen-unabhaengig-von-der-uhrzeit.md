---
slug: pruefungen-unabhaengig-von-der-uhrzeit
status: observed
---
# Automatische Prüfungen liefern zu jeder Uhrzeit dasselbe Ergebnis

**Warum besser:** Eine Prüfung, deren Ergebnis vom Zeitpunkt des Laufs abhängt (Stunden-, Tages- oder Jahreswechsel), schlägt ohne Fehler im Code fehl oder lässt einen Fehler durch; danach wird sie neu gestartet, statt ihr zu glauben.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-12-29 · PR #190 · Die Prüfung des Caddy-Logs las nur die aktuelle Datei, eine Rotation während des Laufs verschob Zeilen in eine andere; jetzt liest sie auch die rotierten Dateien. · discovery
