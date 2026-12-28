---
slug: pflichtangaben-sind-in-der-signatur-pflicht
status: observed
---
# Was der Vertrag verlangt, ist in der Signatur Pflicht

**Warum besser:** Optionale Parameter und ungenutzte Helfer für ein inzwischen verlangtes Feld lassen Aufrufer es weglassen, und der Fehler zeigt sich erst zur Laufzeit. Mit Pflichtparametern und ohne tote Umwege meldet ihn schon der Typcheck.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-12-28 · PR #135 · Die Angabe ist im Aufruf verpflichtend und der ungenutzte Helfer ohne sie ist entfernt · discovery
