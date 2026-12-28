# Token-Register und Ablauf-Erinnerungen

Tokens und Secrets laufen ab. Ein Ablauf, den niemand bemerkt, bricht Releases und Board-Automation
still. Dafür gibt es ein Register ohne Werte und einen wöchentlichen Workflow, der rechtzeitig ein
Erinnerungs-Issue öffnet (Issue #911).

## Bausteine

| Teil | Ort | Aufgabe |
|---|---|---|
| Register | [.github/token-register.yml](../../../../../.github/token-register.yml) | Name, Zweck, Ort, Ablaufdatum, Anleitung und Verantwortliche je Token. Nur Metadaten. |
| Workflow | [.github/workflows/token-expiry.yml](../../../../../.github/workflows/token-expiry.yml) | Läuft montags 07:00 UTC und manuell. Liest das Register und legt Erinnerungen an. |
| Skript | [scripts/ci/token_expiry.py](../../../../../scripts/ci/token_expiry.py) | Prüft das Register, bestimmt die Erinnerungen und vermeidet Doppelte. |
| Anleitungen | dieser Ordner | [PROJECT_TOKEN](project-token.md), [GHCR_PULL_TOKEN](ghcr-pull-token.md), [CODECOV_TOKEN](codecov-token.md) |

## Regeln

- **Keine Werte.** Token, Passwörter oder Teile davon gehören nicht ins Register, in Docs, Issues,
  Commits, Chat oder Logs. Das Skript lehnt Werte ab, die wie GitHub-Tokens aussehen. Das ersetzt
  nicht die eigene Sorgfalt.
- **Werte nur direkt setzen.** `gh secret set` fragt nach dem Wert, `docker login` liest ihn mit
  `--password-stdin`. Beides nie mit dem Wert als Argument.
- **Ein Mensch erneuert.** Erinnerungs-Issues tragen das Label `human-only` und die Priorität P1
  im Text. Die Erneuerung macht eine verantwortliche Person, kein Agent.

## Ablauf

1. Der Workflow findet Tokens, die in 14 Tagen oder früher ablaufen, schon abgelaufen sind, kein
   Datum haben (`unset`) oder in diesem Lauf nicht prüfbar sind (z. B. fehlendes Secret).
2. Er legt je Token genau ein Issue an, Titel `Token-Erinnerung: <NAME> ...`. Gibt es schon ein
   offenes Issue mit diesem Präfix, wird kein zweites angelegt, auch nicht bei anderem Ablaufdatum.
3. Du erneuerst den Token nach der Anleitung des Tokens, trägst das neue Datum im Register ein
   (PR nach `dev`), startest den Workflow manuell und schließt das Issue, wenn er grün läuft.

## Feld `expiry` im Register

| Wert | Bedeutung | Erinnerung |
|---|---|---|
| `auto` | Ablauf liest der Workflow aus der GitHub-Antwort (nur `PROJECT_TOKEN`) | ja, wenn nahe oder nicht lesbar |
| `"JJJJ-MM-TT"` | Manuell eingetragenes Ablaufdatum, in Anführungszeichen | ab 14 Tage vor Ablauf |
| `unset` | Datum noch unbekannt | ja, bis ein Wert steht |
| `none` | Token läuft nicht ab | nein |

Nach jeder Erneuerung das Datum aus der Token-Liste des Anbieters übernehmen (nicht schätzen).
Die Anleitung des Tokens sagt, wo das steht.

## Vor einem Release

Im [Release-Playbook, Abschnitt c](../release-playbook.md) steht die Prüfung. Vor dem Release
darf kein Token-Erinnerungs-Issue offen sein, das einen Ablauf vor dem nächsten Release meldet.
Der PR-Check `Check token register` stellt sicher, dass das Register gültig ist und alle
Anleitungen existieren.

## Lokal prüfen

Ohne Netzwerk und ohne Secrets:

```
python3 scripts/ci/token_expiry.py validate
python3 -m unittest scripts/ci/token_expiry_test.py
```
