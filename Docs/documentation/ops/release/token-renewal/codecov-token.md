# CODECOV_TOKEN

Der Token lädt die Coverage-Berichte aus dem Workflow `tests` zu Codecov hoch
(Job „Upload coverage to Codecov“). Als Repo-Secret liest ihn der Job ohne Umgebung. Ist der Token
gesetzt, bricht ein fehlgeschlagener Upload den Job ab. Ohne Token (Forks, Dependabot) bleibt der
Upload best-effort, siehe [Workflow-Orchestrierung](../../devops/github-actions/workflow-orchestration.md).

| Eigenschaft | Wert |
|---|---|
| Typ | Upload-Token des Repositories bei Codecov (kein GitHub-Token) |
| Laufzeit | unbekannt, bei der Einrichtung prüfen |
| Ort | Repo-Secret `CODECOV_TOKEN` |
| Register | `expiry: unset`, bis die Laufzeit geklärt ist. Siehe unten. |

Die Einrichtung ist offen in [Issue #765](https://github.com/MaxNize/AdventskalenderTombola/issues/765)
(AT-324). Bis dahin ist der Token womöglich nicht gesetzt. Dann bleibt der Upload stumm best-effort.

## Erzeugen

1. Im Codecov-Dashboard das Repository öffnen und die Einstellungen aufrufen.
2. Den Upload-Token des Repositories kopieren, am besten direkt aus dem Dashboard in die Eingabe von
   `gh secret set`, nicht in Chat oder Issue.

## Ablegen

```
gh secret set CODECOV_TOKEN -R <owner>/<repo>
```

Der Befehl fragt nach dem Wert. Ohne `--env`, weil `tests.yml` das Secret ohne Umgebung liest.

## Rotieren

1. Im Codecov-Dashboard einen neuen Upload-Token erzeugen, falls Codecov das anbietet, und den alten
   ungültig machen.
2. Secret wie oben setzen.
3. Einen Lauf der Tests auslösen (Push auf `dev` oder manuell) und prüfen, dass der Schritt
   „Upload coverage to Codecov“ grün ist.
4. Im Register das Datum aktualisieren, siehe unten. Per PR nach `dev`.
5. Das Erinnerungs-Issue schließen, wenn der Workflow `Token expiry check` grün läuft.

## Register aktualisieren

Bei der Einrichtung klären, ob der Upload-Token ein Ablaufdatum hat:

- Hat er keins: `expiry: none` eintragen. Dann erinnert der Workflow nicht mehr.
- Hat er eins: das Datum in Anführungszeichen eintragen, z. B. `expiry: "2027-03-01"`.

Solange nichts davon geklärt ist, bleibt `expiry: unset`. Der Workflow öffnet dann ein
Erinnerungs-Issue, damit die Frage nicht vergessen wird.
