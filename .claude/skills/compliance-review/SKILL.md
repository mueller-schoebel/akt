---
name: compliance-review
description: Informed review of a diff against the known, not-yet-gated review principles. Use on request or before releases; the default blind review is the discovery-reviewer agent.
---

# Compliance-Review

Prüft einen Diff gegen die bekannten Prinzipien. Das ist **nicht** der
Standard-Review (der ist blind, `.claude/agents/discovery-reviewer.md`). Läuft
Discovery ebenfalls, kommt Discovery zuerst.

## Ablauf

1. Checkliste erzeugen: `python3 scripts/check_principles.py --checklist`
   (enthält nur Prinzipien mit Status ≠ `gated`; die gegateten prüft das Gate).
2. Den Diff (`git diff origin/dev...HEAD`) Punkt für Punkt gegen die Checkliste
   prüfen. Zu jedem Verstoß die Fundstelle (Datei:Zeile) nennen.
3. Danach `review-failure-analysis` ausführen. Belege dieses Reviews bekommen den
   Fundmodus `compliance`.
