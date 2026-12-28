---
name: review-failure-analysis
description: Runs after a code review has produced findings. For each finding, determines why the fix is better, how "better" can be measured and checked, and records it in the review principles register. Use right after ReportFindings or a discovery-reviewer run, never before the review.
---

# Review failure analysis

Läuft **nach** dem Review, nie davor. Das Review selbst bleibt blind
(`.claude/agents/discovery-reviewer.md`). Design:
`Docs/documentation/specs/platform/2026-10-02-review-principles-design.md`.

Gibt es keine Findings, nichts erfassen und beenden.

## Ablauf

1. Prinzipien lesen: `Docs/documentation/strategy/process/review/principles/README.md` und die Dateien der
   Prinzipien, die thematisch passen könnten.
2. Für **jedes** Finding drei Fragen beantworten (nicht den Diff beschreiben):
   - Warum ist der Code nach der Korrektur besser?
   - Woran lässt sich „besser“ messen?
   - Wie wird das prüfbar (Lint-Regel, Strukturcheck, Test, Metrik)?
3. Genau einen Vorschlag je Finding machen:
   - **Beleg anhängen** an ein bestehendes Prinzip (Zeile im Belegformat).
   - **Neues Prinzip** als Entwurf mit Status `observed` (aus `template.md`).
   - **Status voranbringen**, falls Messgröße oder Check jetzt konkret benennbar ist
     (`measurable`/`checked` setzen und Pfad der Umsetzungsstelle eintragen).
   - **Gate-Lücke:** Trifft das Finding ein `gated`-Prinzip, als Beleg vermerken
     und darauf hinweisen, dass das Gate nicht vollständig greift.
4. Die Vorschläge gesammelt dem Maintainer zeigen und **auf Bestätigung warten**.
   Nichts ohne Bestätigung ändern.
5. Nach der Bestätigung: Dateien ändern, Beleg-Anzahl und Status im
   `README.md`-Index nachziehen, dann `python3 scripts/check_principles.py`
   ausführen. Fehler beheben, bevor etwas committet wird.

## Belegformat

`- YYYY-MM-DD · <PR/Commit/Session> · <ein Satz: warum besser> · discovery`

Fundmodus `discovery` für blind gefundene Probleme, `compliance` für Funde einer
bewussten Prüfung gegen bekannte Prinzipien.

## Regeln

- Prinzipien beschreiben das **Warum**, nicht den Diff.
- Keine Prinzipien oder Belege erfinden; nur belegen, was das Review wirklich fand.
- Ein Prinzip nie auf `checked`/`gated` setzen, ohne dass die verlinkte Umsetzungsstelle
  existiert (der Validator prüft das).
