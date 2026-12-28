---
slug: imports-auf-modulebene
status: observed
---
# Imports stehen auf Modulebene, nicht inline in Funktionen

**Warum besser:** Modulebene-Imports zeigen Abhängigkeiten sofort, vermeiden versteckte Zyklen-Workarounds und Laufzeitkosten pro Aufruf. Ruff PLC0415 ist in App/Backend/ruff.toml nicht aktiviert, daher noch kein Check.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-10-15 · 293854c6 (PR #578, AT-285) · Inline-Import innerhalb einer Funktion statt auf Modulebene. · discovery
