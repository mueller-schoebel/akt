# Review-Prinzipien

Warum Code nach einem Review besser ist, woran man das misst und wo es geprüft wird.
Design: `Docs/documentation/specs/platform/2026-10-02-review-principles-design.md`.

Neues Prinzip: `template.md` kopieren, in die Tabelle eintragen,
`python3 scripts/check_principles.py` ausführen.

| Prinzip | Status | Belege |
|---|---|---|
| [component-folder-structure](component-folder-structure.md) | gated | 2 |
| [error-codes-statt-message](error-codes-statt-message.md) | observed | 2 |
| [auth-fehlerpfade-fail-closed](auth-fehlerpfade-fail-closed.md) | observed | 4 |
| [token-rotation-atomar-und-wiederverwendung-erkannt](token-rotation-atomar-und-wiederverwendung-erkannt.md) | observed | 3 |
| [doku-folgt-verhalten](doku-folgt-verhalten.md) | observed | 3 |
| [sicherheitszweige-getestet](sicherheitszweige-getestet.md) | observed | 7 |
| [imports-auf-modulebene](imports-auf-modulebene.md) | observed | 1 |
| [rechteverwaltung-nur-strikt-unterhalb](rechteverwaltung-nur-strikt-unterhalb.md) | observed | 1 |
| [allow-list-statt-deny-list](allow-list-statt-deny-list.md) | observed | 2 |
| [pruefung-und-schreiben-atomar](pruefung-und-schreiben-atomar.md) | observed | 2 |
| [geheimnis-und-ziel-aus-derselben-quelle](geheimnis-und-ziel-aus-derselben-quelle.md) | observed | 1 |
| [beobachtbarkeit-bricht-nie-die-fachoperation](beobachtbarkeit-bricht-nie-die-fachoperation.md) | observed | 2 |
| [externe-werte-vor-ausgabe-validieren](externe-werte-vor-ausgabe-validieren.md) | observed | 1 |
| [alarm-messgroessen-einheitlich-definiert](alarm-messgroessen-einheitlich-definiert.md) | observed | 1 |

Wiederkehrende Audit-Befunde werden nach Audit-Triage zu Prinzipien.
