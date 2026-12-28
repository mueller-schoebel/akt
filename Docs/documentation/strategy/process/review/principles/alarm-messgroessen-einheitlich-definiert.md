---
slug: alarm-messgroessen-einheitlich-definiert
status: observed
---
# Eine Größe, die einen Alarm speist, bedeutet über alle Quellen dasselbe

**Warum besser:** Zählt dieselbe Kennzahl je Quelle etwas anderes (Zeilen statt Datensätze, Kopfzeilen mit, mehrfach genannte Datensätze), ist ihre Summe nicht interpretierbar. Schwellen lösen dann Fehlalarme aus oder übersehen echten Abfluss. Eine einheitliche Definition mit getrennter Rohgröße macht Schwellen vergleichbar.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**

- 2026-12-09 · PR #1092 (#1084) · `record_count` zählte bei Excel Kopf- und Titelzeilen mit (leeres Blatt = 1) und bei `draws_zip` dieselben Lose in mehreren Blättern; jetzt `record_count` = Fachdatensätze (leer = 0) und `row_count` = rohe Zeilen, Test über mehrere Exporttypen mit gleichem Bestand. · discovery
