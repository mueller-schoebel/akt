# PROJECT_TOKEN

Der Token liest und schreibt die Felder des Projekt-Boards (Workflow `project-status`) und legt
Audit-Tickets an (`audit-tickets`). Das Board gehört dem Nutzerkonto. Fine-grained-Tokens können
darauf nicht zugreifen, deshalb ist es ein klassischer Token. Zur Sicherheit des Tokens siehe
[Issue-Tracking, Abschnitt Sicherheit](../../../strategy/process/workflows/issue-tracking.md).

| Eigenschaft | Wert |
|---|---|
| Typ | Klassischer Personal Access Token (Tokens classic) |
| Scopes | `repo`, `project`. `write:org` ist nicht nötig. |
| Laufzeit | 90 Tage |
| Ort | Env-Secret `PROJECT_TOKEN` in der Umgebung `project-status`, Fallback Repo-Secret |
| Register | `expiry: auto`. Das Datum liest der Workflow aus dem Header `github-authentication-token-expiration`. |

## Erzeugen

1. GitHub, Settings, Developer settings, Personal access tokens, Tokens (classic), Generate new token.
2. Scopes `repo` und `project` anhaken. Laufzeit 90 Tage.
3. Den Token nicht kopieren und nicht in Chat, Issue oder Commit einfügen.

## Ablegen

Im Terminal im Repo-Verzeichnis, mit Eingabe-Aufforderung für den Wert:

```
gh secret set PROJECT_TOKEN -R <owner>/<repo> --env project-status
```

Hat die Umgebung `project-status` kein Secret, lässt man `--env` weg. Der Workflow fällt dann auf das
Repo-Secret zurück. Welcher Ort gilt, zeigt `gh secret list -R <owner>/<repo> --env project-status`
(nur Namen, nie Werte). Ein Secret in der Umgebung hat Vorrang vor dem Repo-Secret, deshalb nach dem
Setzen immer die Umgebung prüfen.

## Rotieren

1. Neuen Token erzeugen und ablegen (siehe oben).
2. Alten Token unter Tokens (classic) widerrufen.
3. Workflow `Token expiry check` manuell starten. Er muss grün laufen, danach das Erinnerungs-Issue
   schließen.
4. Beim nächsten Lauf von `project-status` und `audit-tickets` prüfen, dass beide grün sind.

## Register aktualisieren

Nichts nötig, solange `expiry: auto` steht. Der Workflow liest das neue Ablaufdatum selbst.

Meldet der Workflow dagegen `kein Ablaufdatum in der Antwort`, hat der Token entweder keinen Ablauf
oder GitHub schickt den Header nicht. Im Token-Menü prüfen. Ein Token ohne Ablauf ist ein Risiko,
deshalb besser neu erzeugen mit 90 Tagen Laufzeit.
