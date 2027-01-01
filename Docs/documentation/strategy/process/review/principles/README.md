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
| [doku-folgt-verhalten](doku-folgt-verhalten.md) | observed | 4 |
| [sicherheitszweige-getestet](sicherheitszweige-getestet.md) | observed | 7 |
| [imports-auf-modulebene](imports-auf-modulebene.md) | observed | 1 |
| [rechteverwaltung-nur-strikt-unterhalb](rechteverwaltung-nur-strikt-unterhalb.md) | observed | 1 |
| [allow-list-statt-deny-list](allow-list-statt-deny-list.md) | observed | 3 |
| [pruefung-und-schreiben-atomar](pruefung-und-schreiben-atomar.md) | observed | 4 |
| [geheimnis-und-ziel-aus-derselben-quelle](geheimnis-und-ziel-aus-derselben-quelle.md) | observed | 1 |
| [beobachtbarkeit-bricht-nie-die-fachoperation](beobachtbarkeit-bricht-nie-die-fachoperation.md) | observed | 2 |
| [externe-werte-vor-ausgabe-validieren](externe-werte-vor-ausgabe-validieren.md) | observed | 1 |
| [alarm-messgroessen-einheitlich-definiert](alarm-messgroessen-einheitlich-definiert.md) | observed | 1 |
| [konflikt-beim-schreiben-liefert-fachliche-antwort](konflikt-beim-schreiben-liefert-fachliche-antwort.md) | observed | 2 |
| [sperren-kurz-und-befristet](sperren-kurz-und-befristet.md) | observed | 1 |
| [gleichartige-pfade-gleich-behandeln](gleichartige-pfade-gleich-behandeln.md) | observed | 1 |
| [pflichtangaben-sind-in-der-signatur-pflicht](pflichtangaben-sind-in-der-signatur-pflicht.md) | observed | 1 |
| [eingaben-an-der-grenze-pruefen](eingaben-an-der-grenze-pruefen.md) | observed | 2 |
| [rueckweg-gehoert-zur-aenderung](rueckweg-gehoert-zur-aenderung.md) | observed | 1 |
| [pruefungen-unabhaengig-von-der-uhrzeit](pruefungen-unabhaengig-von-der-uhrzeit.md) | observed | 1 |
| [ein-fehler-stoppt-nicht-die-uebrigen](ein-fehler-stoppt-nicht-die-uebrigen.md) | observed | 1 |

Wiederkehrende Audit-Befunde werden nach Audit-Triage zu Prinzipien.
