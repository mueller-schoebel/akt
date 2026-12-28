# Claude Code Gate-Reminder (Stop-Hook)

Eine nicht blockierende Erinnerung für den Menschen: Wenn eine Session endet und sich Code seit
dem letzten erfolgreichen Gate-Lauf geändert hat, erscheint eine `systemMessage` mit den
veralteten Bereichen und den Befehlen, die sie wieder grün machen. Gleiche Bauart wie der
Review-Reminder (`review_analysis.py stop`): nur eine Meldung an den Menschen, nie eine
Anweisung an das Modell. Die echte Schranke bleiben Pre-Push-Hooks und CI.

- Code: `.claude/hooks/gate_reminder.py` (reine Funktionen, drei Modi `record`, `stop`, `mark`)
- Tests: `.claude/hooks/gate_reminder_test.py`
- Registrierung: `.claude/settings.json` (`PostToolUse` Matcher `Bash` mit `record`, `Stop` mit `stop`)

## Funktionsweise

1. **Fingerprint pro Bereich**: SHA-256 über Pfad und Inhalt aller geänderten Dateien gegen die
   Merge-Base mit `origin/dev` (Fallback `origin/main`, `dev`, `main`, `HEAD`), inklusive
   gestagter, ungestagter und untracked Dateien. Ein Commit ändert den Fingerprint nicht.
2. **Bereiche**: `backend` (`App/Backend/`), `frontend` (`App/Frontend/`, `App/CustomerPWA/`),
   `tooling` (`.claude/hooks/*.py`, `scripts/*.py`), `docs` (`Docs/`, `*.md`).
3. **Aufzeichnung (`record`)**: Nach jedem erfolgreichen Bash-Aufruf (PostToolUse feuert nur bei
   Exit 0) wird geprüft, ob er ein Gate war. Dann wird der aktuelle Fingerprint der abgedeckten
   Bereiche als grün gespeichert.
4. **Erinnerung (`stop`)**: Weicht der Fingerprint eines Bereichs vom grünen Stand ab, gibt der
   Hook eine `systemMessage` mit Bereichen und Befehlen aus.
5. **State**: `<git-dir>/claude-gate-state.json` (`git rev-parse --absolute-git-dir`), also
   git-ignoriert und pro Worktree getrennt.

## Was als Gate zählt

| Befehl                                                              | deckt ab           |
| ------------------------------------------------------------------- | ------------------ |
| `make lint`, `make test`, `make ci`                                 | backend + frontend |
| dasselbe nach `cd App/Backend` bzw. `cd App/Frontend`               | nur dieser Bereich |
| `npm run lint`, `type-check`, `test`, `test:run`, vitest, `tsc`     | frontend           |
| `npm run test:all`                                                  | backend + frontend |
| `pytest`, `ruff check`                                              | backend            |
| `npm run lint:docs`, `markdownlint`                                 | docs               |
| `python3 -m unittest discover -s .claude/hooks ...`                 | tooling            |

Nicht gezählt: Teilläufe (`pytest x::test`, `-k`, `vitest -t`) und Befehle mit maskiertem
Exit-Status (`| tail`, `|| true`). Dafür gibt es den Helfer
`python3 .claude/hooks/gate_reminder.py mark [backend|frontend|tooling|docs]`.

## Ruhig, einmalig, nie blockierend

- Keine Änderung oder nur `docs`-Änderungen: keine Meldung. `docs` erscheint nur neben
  veraltetem Code.
- Pro unverändertem veraltetem Zustand höchstens eine Meldung (Signatur im State); jede weitere
  Änderung erlaubt eine neue. `stop_hook_active` führt immer zu Stille, es gibt keine Schleife.
- Kein Git-Repo, kaputter State, ungültige Eingabe oder interner Fehler: Exit 0, Fehler nur auf
  stderr.

## Grenzen

- Das Gate-Erkennen beruht auf dem Befehlstext; Aliasse, Skripte und `bash -c` sind unsichtbar.
- Läufe außerhalb der Session (eigenes Terminal) zählen erst nach `mark`.
- Ein Lauf nach Merge-Base-Wechsel (Rebase, Merge von `dev`) macht Bereiche wieder veraltet.

## Tests ausführen

```bash
python3 -m unittest discover -s .claude/hooks -p "*_test.py"
```
