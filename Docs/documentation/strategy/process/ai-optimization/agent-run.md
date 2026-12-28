# Agent-Runner (reduzierter Output)

Voller Lint-/Testoutput ist der größte Token-Verbraucher in Agent-Sessions. `scripts/agent_run.py`
führt die **bestehenden** Gate-Befehle aus und zeigt nur eine verdichtete Sicht. Es gibt keine eigene
Gate-Logik und keine zweite Befehlsfamilie (Drift-Risiko, vgl. AT-191/AT-315): Änderungen an Gates
passieren weiter in `make`/`npm`/den Husky-Hooks.

## Aufruf

```bash
make agent-run TARGET=lint                  # Targets anzeigen: TARGET=list
make agent-run TARGET=test-backend ARGS="--tail 60 --timeout 900"
python3 scripts/agent_run.py docs           # direkt, liefert den exakten Exit-Code
python3 scripts/agent_run.py custom -- <cmd> [args]   # beliebiger Befehl, gleiche Ausgabe
```

| Target                             | Führt aus                                                    |
| ---------------------------------- | ------------------------------------------------------------ |
| `lint`                             | `make lint`                                                  |
| `lint-backend` / `lint-frontend`   | `make -C App/Backend lint` / `npm run lint --prefix App/Frontend` |
| `type-check`                       | `npm run type-check --prefix App/Frontend`                   |
| `docs`                             | `npm run lint:docs --prefix App/Frontend`                    |
| `principles`                       | `python3 scripts/check_principles.py`                        |
| `test` / `test-backend` / `test-frontend` | `make test` / `npm run test:backend` / `npm run test:run --prefix App/Frontend` |
| `pre-push`                         | wie `.husky/pre-push`: lint-frontend, type-check, principles, lint-backend |

## Ausgabe

- Erfolg: pro Schritt `ok <schritt> (Dauer)`, am Ende `PASS ...` mit Logpfad.
- Fehler: `FAIL <schritt> (exit N, Dauer)`, dann nur die ersten `--head` (15) und letzten `--tail` (25)
  Zeilen des fehlgeschlagenen Schritts, ANSI entfernt, aufeinanderfolgende Duplikate als `(xN)`
  gekürzt, lange Zeilen abgeschnitten; danach `log: <pfad>`. Folgeschritte werden nicht ausgeführt.
- Volllog: `.agent-logs/<Zeitstempel>-<target>.log` (git-ignoriert, Verzeichnis per `AGENT_LOG_DIR`
  überschreibbar). Bei abgeschnittener Ausgabe das Log gezielt mit `grep`/`tail` lesen.
- Exit-Code: der des fehlgeschlagenen Schritts, `124` bei `--timeout`, `127` wenn der Befehl fehlt.
  Über `make` wird jeder Fehler von make selbst zu `2` umgeschrieben; für den exakten Code das Skript
  direkt aufrufen.

## Grenzen

- Generischer Filter (Head/Tail), keine tool-spezifischen Parser (pytest, ruff, ...).
- Node/venv werden nicht gewählt: es gilt, was `make`/`npm` aus der aktuellen Shell auflösen
  (Backend-venv erkennt das Makefile selbst; Node 22 vorab per `nvm use 22`).
- Registrierung des Gate-Fingerprints für den Stop-Hook (AT-313) ist noch nicht umgesetzt.
- Tests: `python3 -m pytest scripts/agent_run_test.py`.

## Worktree setup and toolchain (no `PATH=` prefixes)

Agents work in git worktrees, which have no `node_modules` and no backend venv, but the pre-push hook and the
gates need both. Two small helpers remove the need for ad-hoc commands (which trigger permission prompts, because
allow rules do not match commands that start with `PATH=...` or redirect into a file):

- `make agent-setup` links `node_modules`, `App/Frontend/node_modules` and `App/Backend/venv` of the **main checkout**
  into the worktree (existing paths are skipped) and installs the git hooks (`.husky/_`; without it git skips
  every hook silently). It exits 4 if the hooks or a usable backend venv are missing afterwards; if the main
  checkout has no venv, create one in the worktree:
  `uv venv --seed --python 3.13 App/Backend/venv && make -C App/Backend install-dev`. Run `make agent-setup ARGS=--remove` before finishing. Do not use
  it for tasks that change dependencies: there, install for real with
  `make agent-run TARGET=custom ARGS="-- npm ci"` (remove the links first).
  It first compares the main checkout's installed packages (`node_modules/.package-lock.json`) with the worktree's
  `package-lock.json`. On any version drift it does not link the two `node_modules` (the venv is still linked) and
  exits 3: a stale install made tests fail on unchanged `dev` (#1006, antd 6.6.5 installed vs 6.7.1 pinned). Then
  run `make agent-run TARGET=custom ARGS="-- npm ci"` in the worktree, or have a human refresh the main checkout.
- `make agent-run` puts the Node major from `.nvmrc` (22, same as CI) and the backend venv first on `PATH` for every
  step, so a plain `make agent-run TARGET=lint` or `make agent-run TARGET=custom ARGS="-- npm install --package-lock-only"`
  works without any `PATH=` prefix. The matching allow rule is `Bash(make agent-run:*)` / `Bash(make agent-setup:*)`.
