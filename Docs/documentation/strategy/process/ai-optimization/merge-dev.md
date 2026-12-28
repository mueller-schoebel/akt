# Merge nach dev per Agent (`make merge-dev`)

Ein Agent darf PRs **nur nach `dev`** mergen, und nur über dieses eine Target.
Die Promotion `dev` → `main` bleibt ein menschlicher Release-Schritt: das Skript
lehnt jede PR ab, deren Basis nicht `dev` ist.

Voraussetzungen: `gh` ist angemeldet, `python3` ist im `PATH`.

## Aufruf

```bash
make merge-dev PR=<nummer>      # ruft scripts/merge_dev_pr.sh <nummer> auf
```

## Prüfungen

Alle Prüfungen müssen bestehen, sonst wird nichts gemergt. Jeder Ablehnungsgrund
steht auf stderr.

| Prüfung           | Ablehnung, wenn                                                                                                           |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `baseRefName`     | ungleich `dev`; bei `main` mit dem Hinweis, dass das ein menschlicher Release-Schritt ist                                 |
| `state`           | nicht `OPEN`                                                                                                              |
| `isDraft`         | Draft                                                                                                                     |
| `mergeable`       | nicht `MERGEABLE` (`UNKNOWN` heißt: GitHub rechnet noch, später erneut versuchen)                                         |
| Checks            | ein Check endet nicht in `SUCCESS`, `SKIPPED` oder `NEUTRAL` (ausstehend, fehlgeschlagen, abgebrochen); Commit-Status zählen über `state` |
| `CI Status Check` | fehlt oder ist nicht `SUCCESS` (`SKIPPED` reicht nicht)                                                                   |
| Head-Commit       | keine gültige 40-stellige Commit-ID                                                                                       |

Lief ein Check auf dem Head-Commit mehrfach, ersetzt nur ein **neuerer erfolgreicher** Lauf
(`SUCCESS`) ein älteres, abgeschlossenes Ergebnis. Beispiel: Eine als Draft geöffnete PR behält
den absichtlich roten Lauf von `PR Fast Check`; nach „Ready for review“ zählt der neue Lauf.
Dafür muss alles zutreffen:

- Beide Läufe gehören zur selben Workflow-**Datei** und zum selben Check. Gleiche Anzeigenamen
  reichen nicht, denn eine PR kann einen eigenen Workflow mit denselben Namen mitbringen.
- Beide Läufe wurden durch `pull_request` auf dem Branch dieser PR ausgelöst.
- Der neue Lauf hat die höhere Run-ID **und** die spätere Startzeit.
- Der Branch gehört nur zu dieser einen PR, und ihre Basis wurde nie geändert. Sonst könnte ein
  Lauf für `main` ein Ergebnis für `dev` ersetzen, denn ein Lauf nennt seine PR nicht.

Diese Angaben kommen aus einer GraphQL-Abfrage. Schlägt sie fehl oder ist sie unvollständig,
zählt jedes Ergebnis. Ein neuerer Lauf, der fehlschlug, abgebrochen wurde, noch aussteht oder
übersprungen wurde, ersetzt nichts.

`CI Status Check` (`tests.yml`) läuft auch bei PRs nach `dev`. Dort überspringt
das Gate nur die Full Suite; der Check ist grün, wenn alles Erwartete gelaufen ist.

Der Merge ist an den geprüften Commit gebunden
(`gh pr merge --merge --match-head-commit <headRefOid>`). Ein Push nach der
Prüfung lässt den Merge scheitern, statt ungeprüften Code zu übernehmen.

## Berechtigung für Agenten

Die Freigabe setzt der Mensch in den eigenen Claude-Code-Einstellungen. Dieses
Repo ändert keine Settings-Dateien.

```text
Bash(make merge-dev:*)
```

Die Regel gilt nur für dieses Target. Push nach `dev` oder `main` bleibt durch
`.claude/hooks/pretooluse_guard.py` gesperrt.

## Absicherung des Targets

- Die Basis-Prüfung lässt nur `dev` zu. `main` wird ausdrücklich abgelehnt.
- Die Allow-Regel ist ein Präfix-Match und akzeptiert beliebige Anhänge. Deshalb
  bricht das Makefile ab bei weiteren Zielen, bei einer anderen Makefile-Datei
  (`-f`) und bei jeder Kommandozeilen-Variable außer `PR` (z. B. `GH=`, `SHELL=`,
  `PATH=`).
- `PR` wird als Umgebungsvariable an das Skript übergeben und nie in die
  Shell-Zeile eingesetzt. Ein Wert wie `1"; …` wird als Daten abgelehnt.

## Bekannte Grenzen

- Startet der Push fast gleichzeitig mit „Ready for review“ (z. B. bei `make pr`), entstehen zwei
  Läufe, und einer bricht den anderen ab. Ist der Draft-Lauf der neuere, bleibt `PR Fast Check`
  rot. Den älteren Lauf erneut zu starten hilft nicht, weil er die niedrigere Run-ID behält.
  Abhilfe: neuer Commit. Vermeiden: die PR vor dem letzten Push auf „Ready“ setzen.
- Manuell gestartete Läufe (`workflow_dispatch`) stehen nicht im `statusCheckRollup` der PR. Sie
  blockieren den Merge nicht und ersetzen auch kein rotes Ergebnis.
- `make -C <verzeichnis>` wird nicht abgefangen; dann läuft das Makefile des
  anderen Verzeichnisses.
- Umgebungs-Präfixe wie `GH=/pfad make merge-dev PR=5` sind nicht gesperrt. Ob die
  Berechtigungsregel solche Aufrufe erfasst, entscheidet der Matcher von Claude
  Code. Vor dem Verlassen auf die Regel prüfen.
- Der Pretooluse-Guard sieht nur die Bash-Zeile des Agenten, nicht die
  `gh pr merge`-Aufrufe im Skript.
- Das Target ändert keine Jira-Tickets.

## Tests

```bash
python3 -m unittest scripts/merge_dev_pr_test.py   # alternativ: python3 -m pytest scripts/merge_dev_pr_test.py
```

Die Tests laufen gegen ein gefälschtes `gh` (über die Variable `GH`) und das
echte Makefile. Im PR-Check für `dev` läuft der Test im Backend-Job von
`.github/workflows/pr-dev-checks.yml`.
