# Release-Playbook: dev nach main

Ziel: ein Release von `dev` nach `main` mit möglichst wenig menschlicher Arbeit. Menschen prüfen
nur die Hochrisiko-Gruppen A (Migrationen) und B (Security/Auth), führen die Browser-Proben aus und
klicken den Merge des Release-PRs. Der Rest läuft über Skripte, Gates und Agenten.

Zeitbedarf: Wartezeiten stammen aus Release 3.9. Dauern mit `[Dauer messen]` sind noch nicht
gemessen und werden beim nächsten Release eingetragen.

Im öffentlichen Repo `mueller-schoebel/akt` erstellt `release.yml` nach dem Merge automatisch den Tag `vX.Y.Z` und das
GitHub-Release mit den Release Notes. Ein Commit auf `main` entsteht dabei nicht (#102). Tag und Release nicht von Hand
anlegen. Ohne `feat`-, `fix`-, `perf`-, `revert`- oder Breaking-Commit seit dem letzten Tag gibt es kein neues Release.

Übergangslösung beim Deploy: Test-Deploy und Prüfung (Schritte 3 und 4) folgen erst nach Merge und Tag, danach startet
ein Mensch den Prod-Deploy desselben Tags. Der Tag muss vor dem Deploy existieren, weil die Versionsanzeige aus ihm
abgeleitet wird. Das Deploy wird im privaten Betriebsrepo ausgeführt (`deploy-from-public`); in diesem Repo gibt es
weder einen Deploy-Workflow noch einen Self-hosted-Runner. Das Dev Deploy Gate ist hier vorerst kein Pflicht-Check.

Verwandt: Stolpersteine und Rollback ·
[Browser-Proben](release-browser-probes.md) ·
[Issue-Tracking](../../strategy/process/workflows/issue-tracking.md) · [Skripte](../../../../scripts/release/) ·
[Dev Deploy Gate](../devops/github-actions/deploy-gate/dev-deploy-gate.md)

## a) Ablauf

| # | Schritt | Dauer | Wer |
|---|---|---|---|
| 1 | **Freeze dev:** keine Merges nach `dev`, bis der Release-PR offen ist. Head-SHA notieren. | sofort | Mensch (Entscheidung) |
| 2 | **Briefing erzeugen:** `python3 scripts/release/release_briefing.py --output .local/release-briefing.md` | ca. 1 min | Agent |
| 3 | **Test-Deploy des finalen SHA:** `gh workflow run deploy.yml -f environment=test --ref dev` | ca. 22 min (Image-Build) | Agent |
| 4 | **Test prüfen:** `python3 scripts/release/smoke_check.py --base-url <TEST_URL>` (ohne `--expect-hsts`, `--expect-hardening` und `--expect-no-audit-broker`), danach die Proben aus Block B | Smoke: Sekunden; Proben: `[Dauer messen]` | Smoke: Agent; Proben: Mensch |
| 5 | **Release-PR öffnen:** `dev` nach `main`, Body nach der Vorlage unten | ca. 5 min | Agent |
| 6 | **Gates abwarten:** Dev Deploy Gate, CI Status Check, Full Suite Verified | Full Suite ca. 30 min | Agent beobachtet |
| 7 | **Merge** des Release-PRs als Merge-Commit | Sekunden | Mensch |
| 8 | **Release-Kette und Prod-Deploy beobachten:** Workflow „Release (semantic)“ (Tag und GitHub-Release), danach `deploy.yml` (Umgebung production) | `[Dauer messen]` | Agent |
| 9 | **Prod prüfen:** `python3 scripts/release/smoke_check.py --base-url <prod-url> --expect-hsts --expect-hardening --expect-no-audit-broker --expect-version <X.Y.Z>` (`--expect-hardening` erst ab dem Release mit #1013: Permissions-Policy, `Server` ohne Version; `--expect-hsts` verlangt ab demselben Release `includeSubDomains`) | Sekunden | Agent |
| 10 | **Issues prüfen:** `Closes`-Issues schließen mit dem Merge nach `main`; `Refs`-Issues schließen nicht automatisch und werden per Hand auf Done gesetzt | ca. 5 min | Agent, Mensch bestätigt |

Schritt 3 startet erst nach dem Freeze, weil jeder neue Commit auf `dev` einen neuen SHA und damit
einen neuen Test-Deploy erzwingt (siehe Stolpersteine).

### Vorlage für den Release-PR (dev nach main)

```markdown
## Inhalt
Je Risikogruppe (A bis E aus dem Briefing) ein Satz mit PR-Nummern.

## Geprüft
- Briefing: `.local/release-briefing.md`, Head-SHA `<sha>`
- Test-Deploy des Head-SHA: Deployment `<id>`, Smoke-Check Test: OK
- Browser-Proben Block B: `<Ergebnis>`

## Einschränkungen
Bekannte Stolpersteine, offene Befunde, nicht verifizierte Punkte.

## Tickets
Closes #<n> für jede Issue, die mit diesem Release fertig wird (Refs-Liste des Briefings prüfen).
```

## b) Wer macht was

| Aufgabe | Mensch | Agent oder Skript |
|---|---|---|
| Freeze-Entscheidung | ja | Hinweis im Briefing |
| Review Gruppe A (Migration lesen, Downgrade, Sperrzeit) | ja | Briefing listet die Dateien |
| Review Gruppe B (Auth/Security) im Browser | ja, Zugangsdaten bleiben beim Menschen | Proben-Text liefert [Browser-Proben](release-browser-probes.md) |
| Gruppe C (Workflow- und Compose-Diffs) | Stichprobe bei Rechten und Secrets | Diff lesen und Auffälligkeiten melden |
| Gruppen D und E | nein (Stichprobe oder überfliegen) | Tests und Gates |
| Merge des Release-PRs | ja (ein Klick) | nicht erlaubt |
| Repo-Einstellungen, Rulesets, Secrets, Environment-Variablen | ja | nicht erlaubt |
| Server-Zugriff: Rollback, Restore, Schlüssel | ja | Befehle stehen in Stolpersteine |
| Briefing, Smoke-Checks, Release-PR-Text, Issue-Status | nein, nur Ergebnis prüfen | ja |

## c) Automatische Prüfungen und wo sie laufen

| Prüfung | Wo | Bedeutung |
|---|---|---|
| [release_briefing.py](../../../../scripts/release/release_briefing.py) | lokal oder Agent | Review-Dokument: Gruppen mit Checkliste, Closes-Liste, neue Migrationen, Test-Deploy-Status des Head-SHA |
| [smoke_check.py](../../../../scripts/release/smoke_check.py) | lokal oder Agent, gegen Test und Prod | Health, Seiten, Service Worker, Cache-Header, Security-Header, Broker aus (nur mit Flag), Version (nur Hinweis) |
| Dev Deploy Gate | `.github/workflows/main-deploy-gate.yml` (PR nach main) | Der Head-SHA braucht ein erfolgreiches Test-Deployment; PRs nach main müssen aus `dev` kommen. Details: [dev-deploy-gate.md](../devops/github-actions/deploy-gate/dev-deploy-gate.md) |
| CI Status Check | `tests.yml`, `scripts/ci/release_gate.py ci-status` | Wertet alle Job-Ergebnisse aus. Ein übersprungener Job ist nur erlaubt, wenn das Gate die Full Suite bewusst ausgelassen hat |
| Full Suite Verified | `tests.yml` (Check-Run auf dem PR-Head) | Vollständige Suite, ca. 30 min. Ohne grünen Check kein Release |
| verify-release | `release.yml`, `scripts/ci/release_gate.py verify-release` | Prüft vor dem Release, dass der Merge-Commit auf `main` aus einem PR mit grüner Full Suite stammt |
| Nächtlicher Voll-Lauf auf dev | `.github/workflows/nightly-full.yml` (täglich 01:23 UTC; plus manuell) | Startet `tests.yml` auf dev. Rot oder abgebrochen: Issue „Nightly full run failed“ (Label `bug`) anlegen oder kommentieren. Grün: Issue kommentieren und schließen. Details: Abschnitt d |
| Audit-Wächter | `audit-watchdog.yml` im privaten Audit-Repository (täglich, plus manuell), Register `.github/audit-register.yml` | Prüft die Heartbeats der geplanten Audits. Überfällig, rot oder nie gestartet: Issue „Audit überfällig: <name>“ (Label `bug`). Details: Abschnitt e |
| Audit-Gate (optional) | `release.yml`, `scripts/ci/release_gate.py audit-gate` | Nur Warnung, außer `AUDIT_GATE_ENFORCE` ist exakt `true`. Abschnitt e |
| Token-Erinnerungen | `.github/workflows/token-expiry.yml` (montags, plus manuell) | Ein Issue je Token, wenn ein Ablauf in 14 Tagen oder früher ansteht, der Token abgelaufen ist oder kein Datum hat. Vor dem Release darf kein Erinnerungs-Issue offen sein, das den Release betrifft. Register und Anleitungen: [Token-Register](token-renewal/README.md) |
| deploy.yml | nach „Release (semantic)“ auf main, Umgebung production | Ablauf: Snapshot, Backup, Migration, Release. Schlägt `release` fehl, ruft der Workflow `deploy.sh rollback` auf |

Die Prüfungen laufen in dieser Reihenfolge: Briefing und Test-Deploy vor dem Release-PR, Gates auf dem
PR, Verifikation vor dem Release, Smoke-Check nach dem Prod-Deploy.

## d) Nächtlicher Voll-Lauf auf dev

Der Workflow [nightly-full.yml](../../../../.github/workflows/nightly-full.yml) (Issue #903) startet
`tests.yml` auf dem aktuellen dev-Head. Wegen des CI-Minutenbudgets (#946,
[ci-minutes-budget.md](../devops/github-actions/pr-checks/ci-minutes-budget.md)) läuft er **vorübergehend nur wöchentlich** (sonntags 01:23 UTC)
statt täglich, bis der Audit-Runner (`AUDIT_RUNNER`, #933) die Last trägt oder das Repo öffentlich ist. Der Name
„nightly“ bleibt. Das ist dieselbe Suite wie beim Release-PR (Backend,
Frontend, Customer PWA, Security, Docker, Migrationen, Integration, E2E), ca. 30 min. Die Timeouts der
Jobs gelten unverändert aus `tests.yml`. Der Lauf braucht kein Secret; der Report-Job hat als einziger
`issues: write`.

- **Rot** (fehlgeschlagen, abgebrochen oder ohne Ergebnis): Issue „Nightly full run failed“ (Label `bug`)
  wird angelegt oder kommentiert, mit Link auf den Nightly-Lauf, auf den Voll-Lauf und auf den dev-Commit.
  Ein Abbruch durch einen zweiten Lauf auf dev zählt als rot, weil `tests.yml` pro Ref abbricht. Dann
  den Nightly-Lauf neu starten.
- **Grün**: Das Issue bekommt einen Kommentar und wird geschlossen.
- **Aktivierung**: GitHub startet Cron-Läufe nur vom Default-Branch `main`. Die Nacht-Läufe beginnen also
  erst, wenn die Datei mit dem nächsten Release nach `main` gelangt. Davor liefert
  `gh workflow run tests.yml --ref dev` dasselbe Suite-Ergebnis von Hand, ohne Issue-Meldung.

**Nutzung im Release.** Ein grüner Nightly-Lauf auf dem Release-Head oder auf einem seiner Vorfahren ist eine
gültige Grundlage. Bei einem Vorfahren decken die späteren Commits nicht ab, was der Lauf geprüft hat. Diese
Commits prüft nur der eigene Voll-Lauf des Release-PRs, und den bekommen PRs nach `main` immer. Das Ergebnis
erfragt man so:

```bash
gh run list -R mueller-schoebel/akt --workflow tests.yml --branch dev \
  --event workflow_dispatch --status success --limit 5 --json headSha,url,createdAt
```

Ob ein `headSha` ein Vorfahr des Release-Heads ist, prüft man mit `git merge-base --is-ancestor <headSha> <release-head>`.

**Automatischer Effekt.** Jeder `tests.yml`-Lauf legt die Check-Runs „Full Suite Verified“ und „CI Status
Check“ auf seinem Commit an, also auch der Nightly-Lauf auf dem dev-Head. `release.yml` (verify-release) liest
je Check-Name den neuesten Check-Run am PR-Head, sortiert nach `started_at`. In Dispatch-Läufen (manuell oder
Nightly) wird „Full Suite Verified“ derzeit immer übersprungen, weil der Job nur in PRs nach `main` läuft (#172). Ein solcher Skip wird ignoriert, wenn „CI Status
Check“ im selben Lauf grün ist (Issue #106): Er verdeckt den früheren Nachweis des Release-PRs nicht, ist aber
auch selbst kein Nachweis und hebt einen roten Lauf nicht auf. Ein neuerer roter, abgebrochener oder noch
laufender Lauf auf demselben SHA verweigert das Release weiterhin. Der Gate-Check akzeptiert nur den gleichen
SHA, Vorfahren zählen für ihn nicht. Ob Dispatch-Läufe künftig als Nachweis zählen sollen, ist noch offen.

## e) Audit-Wächter und optionales Audit-Gate (Issue #932)

Der Workflow audit-watchdog.yml (im privaten Audit-Repository `mueller-schoebel/akt-audits`) prüft täglich, ob jeder
geplante Audit im Heartbeat-Register [audit-register.yml](../../../../.github/audit-register.yml) innerhalb seiner
Frist gelaufen ist und ob der letzte Lauf grün war. Ein Lauf, dessen Jobs nie gestartet sind (Abrechnung oder
Ausgabenlimit der gehosteten Runner), zählt als rot. Pro Problem gibt es genau ein Issue „Audit überfällig: <name>“
(Label `bug`). Es wird bei jedem Wächter-Lauf kommentiert und geschlossen, sobald der Audit wieder im Plan ist.
Details und Betrieb: audit-watchdog.md.

**Audit-Gate im Release (optional).** `release.yml` (Job verify-tested) prüft nach verify-release den letzten
geplanten Lauf von `security-scans` und `nightly-full`. Standard ist nur eine Warnung im Lauf-Log. Erst wenn die
Repository-Variable `AUDIT_GATE_ENFORCE` exakt auf `true` steht, verweigert der Gate das Release bei rot, überfällig
oder nicht lesbar. Die Variable setzt ein Mensch unter Settings > Variables. Vorher gilt:

- Den Gate erst auf `true` setzen, wenn beide Audits auf main mindestens einmal grün gelaufen sind. Solange
  `nightly-full` auf main noch keinen Lauf hat (die Datei ist dort noch nicht), meldet der Gate „überfällig“ und
  würde im Erzwingungsmodus jedes Release verweigern.
- Zählt nur der geplante Lauf (`schedule`) auf main. Ein Re-run wird am ersten Versuch gemessen: Ergebnis und
  Startzeit des ersten Versuchs entscheiden. Ein roter geplanter Lauf bleibt rot, auch nach einem grünen
  Re-run. Erst der nächste grüne geplante Lauf löst ihn. Manuelle Läufe zählen nicht; sie stehen nur als
  Hinweis im Befund.
- Override: `AUDIT_GATE_OVERRIDE=true` zusammen mit einer nicht leeren `AUDIT_GATE_OVERRIDE_REASON` erlaubt das
  Release auch im Erzwingungsmodus. Akteur und Begründung stehen in der Job-Zusammenfassung. Ohne Begründung oder
  ohne `AUDIT_GATE_ENFORCE=true` ändert der Override nichts.
- **Verdrahtung in `release.yml`:** Der Gate-Schritt liest `AUDIT_GATE_OVERRIDE` und `AUDIT_GATE_OVERRIDE_REASON`
  aus Repository-Variablen (vor dem Release setzen, danach wieder löschen) und hat
  `continue-on-error: ${{ vars.AUDIT_GATE_ENFORCE != 'true' }}`: im Warnmodus kann der Schritt das Release nie
  scheitern lassen. Den Erzwingungsmodus (`AUDIT_GATE_ENFORCE=true`) erst setzen, wenn beide Audits auf `main`
  grün gelaufen sind.
- Ein roter Audit blockiert dann jedes Release, bis der nächste geplante Lauf grün ist oder der Befund behoben
  ist. Eine Ausnahme ist nur das Zurücksetzen der Variable auf `false`; dann bleiben die Befunde als Warnungen
  im Log des Release-Laufs. Die Begründung gehört in den Release-PR.
