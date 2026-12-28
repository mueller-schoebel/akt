# Claude Code PreToolUse Guard

Ein Komfort-Guard gegen ehrliche Versehen von Claude-Code-Agenten. Er ist **keine**
Sicherheitsgrenze: die echte Schranke ist der Branch-Schutz (AT-241). Abgrenzung zu AT-198:
dort geht es um die CI-/Pre-Push-Gates selbst, hier um das Verhindern, dass ein Agent diese
Gates stillschweigend umgeht oder verändert.

- Code: `.claude/hooks/pretooluse_guard.py` (Regeln als reine Funktionen)
- Tests: `.claude/hooks/pretooluse_guard_test.py`
- Registrierung: `.claude/settings.json` (`PreToolUse`, Matcher `Edit|Write|MultiEdit|NotebookEdit` und `Bash`)

## Regeln

| Werkzeug      | Auslöser                                                                                                                         | Entscheidung |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| Edit/Write    | Guard-Konfiguration: `.claude/hooks/`, `.claude/settings*` (auf jedem Branch)                                                     | ask          |
| Edit/Write    | übrige Gate-Dateien (Workflows, Makefiles, `.husky/`, Lint-/Typ-/Coverage-Configs, `scripts/check_*.py`) in einem verlinkten Worktree auf `feat/`, `fix/`, `chore/`, `docs/`, `ci/`, `refactor/`, `test/`, `perf/`, `build/` | allow + Log  |
| Edit/Write    | übrige Gate-Dateien sonst (Haupt-Checkout, anderes Repo, `dev`/`main`, detached HEAD, `audit/*`, `dependabot/*`, `release*`, `hotfix*`, unbekannt) oder wenn das Log nicht geschrieben werden kann | ask          |
| Edit/Write    | bereits angewendete Alembic-Migration (in `origin/dev` oder `HEAD` getrackt)                                                      | deny         |
| Bash          | `--no-verify`, `git commit -n`, `HUSKY=0`                                                                                        | deny         |
| Bash          | Force-Push ohne `--force-with-lease`                                                                                             | deny         |
| Bash          | Push nach `dev`/`main` (auch `HEAD:dev`, oder blankes `git push` auf `dev`/`main`)                                              | deny         |
| Bash          | `core.hooksPath` ändern                                                                                                          | deny         |
| Bash          | `rm -rf` außerhalb von `node_modules`/`dist`/`coverage`/`.cache`, `git reset --hard`, `git clean -f`                              | ask          |
| Bash          | neue Abhängigkeiten (`npm install <pkg>`, `pip install <pkg>`, `poetry/uv add`; Begründung nötig), Release-Tags                   | ask          |

Nicht betroffen: neuer Branch, Commit, `git push -u origin <feature-branch>`,
`git push --force-with-lease`, `gh pr create`, `npm install`/`npm ci` ohne Paketnamen.

## Gate-Dateien: Freigabe durch den Orchestrator

Entscheidung des Maintainers (2026-12-05): Für gewöhnliche Gate-Dateien genügt die Freigabe
des Orchestrators (PO-Agent bzw. der Maintainer, wenn er direkt mit einem Agenten arbeitet);
die menschliche Bestätigung entfällt. Die Änderung landet ohnehin auf einem Feature-Branch und
läuft über einen PR, den der Orchestrator reviewt.

- Erlaubt ist die Bearbeitung nur, wenn die Datei (nach Auflösen von Symlinks) in einem
  **verlinkten Worktree** liegt (`git rev-parse --git-dir` ≠ `--git-common-dir`) und dessen
  Branch mit `feat/`, `fix/`, `chore/`, `docs/`, `ci/`, `refactor/`, `test/`, `perf/` oder
  `build/` beginnt. Der Haupt-Checkout zählt nie, auch wenn dort gerade ein Feature-Branch
  ausgecheckt ist: Ein Agent auf `dev` könnte sonst kurz `git checkout -b x` machen, editieren
  und zurückwechseln. Agenten arbeiten ohnehin immer in einem eigenen Worktree.
- Jede so erlaubte Bearbeitung hängt eine Zeile an `~/PO_GATE_EDIT_LOG.md` an
  (ISO-Zeitstempel, aufgelöster Pfad, Branch), damit nachvollziehbar bleibt, welche
  Gate-Dateien ohne menschliche Bestätigung geändert wurden. Pfad und Branch werden
  JSON-kodiert (Backticks zusätzlich escaped), damit ein Pfad mit Zeilenumbruch keine Einträge
  fälschen kann. Lässt sich die Zeile nicht schreiben, fragt der Guard (fail closed); eine
  Exception wirft er trotzdem nie.
- Ausnahme: die Konfiguration des Guards selbst (`.claude/hooks/`, `.claude/settings*`) fragt
  immer. Könnten Agenten sie still ändern, könnten sie jede verbleibende `deny`-Regel entfernen.
- Geprüft wird sowohl der normalisierte Pfad (`..` aufgelöst) als auch der `realpath`
  (Symlinks aufgelöst); trifft eine der beiden Formen eine Regel, gilt die strengere. Die
  Guard-Konfiguration wird zuerst und ohne Beachtung der Groß-/Kleinschreibung geprüft, also
  auch vor der `node_modules`-Ausnahme (`.claude/hooks/node_modules/x.py` fragt).
- `.github/workflows/release*` und `.husky/` sind bewusst gewöhnliche Gate-Dateien.

## Funktionsweise

- Vor dem Matching werden Heredoc-Inhalte und Strings mit Leerzeichen entfernt, damit
  Commit-Messages und PR-Bodys keine Fehlalarme auslösen.
- Mehrere Befehle (`&&`, `;`, `|`) werden einzeln geprüft; `deny` schlägt `ask`.
- Bei jedem internen Fehler gibt der Hook eine Meldung auf stderr aus und beendet sich mit
  Exit 0, damit die Session nie blockiert.

## Grenzen

- `bash -c "..."`, `eval` und Skripte, die Git intern aufrufen, werden nicht durchleuchtet.
- Eine `ask`-Entscheidung muss der Mensch bestätigen; die Regeln lassen sich per Hand umgehen.
- Der Guard ist ein Komfort-Guard gegen Versehen, keine Sicherheitsgrenze. Nicht geschützt sind
  insbesondere:
  - Schreibzugriffe per Bash (`sed -i`, `echo … >`, `cp`, `tee`), auch auf Gate-Dateien und
    die Guard-Konfiguration;
  - `.git/hooks/` und `.git/config`;
  - `.claude/agents/`, `.claude/skills/`, `.claude/commands/`.

## Tests ausführen

```bash
python3 -m unittest discover -s .claude/hooks -p "*_test.py"
```
