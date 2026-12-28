# Review-Prinzipien — Design

Stand: 2026-10-02 · Status: Umgesetzt (siehe Plan `2026-10-02-review-principles-plan.md`)

## Problem

Review-Feedback behebt Fehler im jeweiligen PR, aber das **Warum** geht
verloren: Welches Prinzip wurde verletzt, und woran erkennt man objektiv, dass
der Code danach „besser“ ist? Ohne diese Antwort bleiben Reviews manuell,
wiederholen sich und werden nie zu automatischen Prüfungen.

## Ziele

1. Zu jedem Review-Feedback wird das **zugrunde liegende Prinzip** festgehalten
   (Warum ist es besser?), nicht der Diff (Was wurde geändert?).
2. Jedes Prinzip durchläuft eine explizite Operationalisierung: beobachtet →
   messbar → prüfbar → gegatet. Ab „prüfbar“ verweist der Eintrag auf die
   **Umsetzungsstelle** im Repo.
3. Neue Prinzipien werden durch ein **blindes** Review entdeckt, nicht durch
   ein Review, das schon die bekannten Prinzipien kennt.
4. Wiederholte Funde sind sichtbar und priorisieren, welches Prinzip als Nächstes
   ein Gate bekommt.

## Nicht-Ziele

- Kein Tagging von Review-Kommentaren mit Prinzip-IDs und kein Zähl-Skript.
- Kein automatisches Committen von Einträgen; jeder Eintrag wird bestätigt.
- Kein Ersatz für `common-pitfalls/` (beschreibt konkrete Stolperfallen) und
  `architecture/decisions/` (ADRs). Prinzipien dürfen darauf verweisen.
- Keine Gates in dieser Spec selbst; sie entstehen später pro Prinzip.

## Befund zur Datenlage

In den letzten 40 gemergten PRs (#511–550) gibt es keine Inline-Review-Kommentare
und keine Review-Bodies. Kommentare (14 PRs) sind fast ausschließlich
Merge-Entscheidungen zu Dependabot-PRs, und alle laufen unter dem Account des
Maintainers, sodass sich Claude-Kommentare per `gh` nicht filtern lassen. Das
Prinzip-Signal entsteht daher überwiegend in Terminal-Reviews und Sessions.
**Konsequenz:** Die Erfassung muss an der Quelle (im Review/in der Session)
ansetzen, nicht über eine nachträgliche GitHub-Auswertung.

## Design

### 1. Prinzip-Datei

Ablage: `Docs/documentation/strategy/process/review/principles/<slug>.md`, eine Datei pro Prinzip.

```markdown
---
slug: error-codes-statt-message
status: observed | measurable | checked | gated
---
# Titel als Aussage
**Warum besser:**   Wirkung, die ohne das Prinzip ausbleibt.
**Woran messbar:**  Messgröße oder Prüffrage; leer solange `observed`.
**Prüfbar durch:**  Ab `checked`: Dateipfad + Regel/Skript (verlinkt).
**Gate:**           Ab `gated`: Hook/CI-Step, an dem es blockiert (verlinkt).
**Belege:**         Datum · PR/Commit/Session · ein Satz · Fundmodus
```

Statusstufen:

| Status | Bedeutung | Pflichtfelder |
|---|---|---|
| `observed` | In Reviews aufgetaucht, Begründung formuliert | Warum, Belege |
| `measurable` | Es gibt eine Messgröße oder objektive Prüffrage | + Woran messbar |
| `checked` | Ein Check existiert, läuft aber nicht blockierend | + Prüfbar durch (Fundstelle) |
| `gated` | Der Check blockiert (pre-push/CI) | + Gate (Fundstelle) |

Die Häufigkeit eines Prinzips ist die Länge seiner Belegliste. Der Fundmodus
im Beleg ist `discovery` (blind gefunden) oder `compliance` (durch bewusste
Prüfung gegen bekannte Prinzipien gefunden).

Ein Index (`Docs/documentation/strategy/process/review/principles/README.md`) listet alle Prinzipien mit
Status und Anzahl der Belege.

### 2. Zwei Review-Modi

| | Discovery (blind) | Compliance (informiert) |
|---|---|---|
| Frage | Was ist schlecht, und warum? | Wurden die bekannten Prinzipien eingehalten? |
| Kontext | kein Prinzip-Index | Prinzipien mit Status ≠ `gated` als Checkliste |
| Ergebnis | neue Prinzipien, Lücken bestehender Gates | Verstöße gegen bekannte Prinzipien |

- **Discovery ist der Standard** und läuft in einem separaten Kontext ohne
  Index, damit die Prinzipien das Ergebnis nicht färben. `CLAUDE.md`/`AGENTS.md`
  sind ohnehin im Kontext und bleiben es.
- **Compliance** läuft auf Wunsch oder vor Releases. `gated`-Prinzipien sind
  ausgenommen, das Gate erledigt sie deterministisch. Die Checkliste schrumpft
  mit fortschreitender Operationalisierung.
- Laufen beide, kommt Discovery zuerst.

### 3. Fehleranalyse nach dem Review

Nach den Findings eines Discovery-Reviews wird je Finding gefragt:

1. Warum ist die Korrektur besser?
2. Wie ließe sich „besser“ messen?
3. Wie wird das prüfbar?

Das Ergebnis ist je Finding genau einer dieser Vorschläge:

- **Beleg anhängen** an ein bestehendes Prinzip.
- **Neues Prinzip** als Entwurf (`observed`).
- **Status voranbringen**, wenn Messgröße oder Check jetzt vorgeschlagen werden
  können.
- **Gate-Lücke:** Das Finding trifft ein `gated`-Prinzip. Das Gate greift
  offenbar nicht vollständig, was als Beleg am Prinzip vermerkt wird und seine
  Priorität erhöht.

Jeder Vorschlag wird vom Maintainer bestätigt, bevor die Datei geändert wird.

### 4. Einbindung ins Review (Hook)

Ein Stop-Hook in `.claude/settings.json` erinnert **nach** einem Review den
Maintainer, die Fehleranalyse zu starten. Er zeigt nur eine Meldung
(`systemMessage`) und höchstens einmal pro abgeschlossenem Review. Ein Hook, der
den Prinzip-Index vor dem Review einspeist, ist ausdrücklich nicht vorgesehen
(Blindheit).

Der Hook **blockiert nie** und gibt dem Modell keine Anweisungen. Projekt-Hooks
gelten für jede Session in diesem Repo, auch für Agenten mit anderer Aufgabe
(z. B. Deploy). Eine blockierende oder instruierende Erinnerung hat einen solchen
Agenten aus seiner Arbeit gerissen und ohne Bestätigung Prinzipien committen lassen.
Die Analyse selbst startet der Maintainer bewusst mit dem Skill
`review-failure-analysis`. Die Gates, um die es letztlich geht, sind davon
unabhängig (Husky/CI).

## Offene Punkte

1. **Hook-Spike (erledigt, 2026-10-02):** Hooks werden innerhalb einer laufenden
   Session neu geladen. `PostToolUse` feuert für den `Skill`-Aufruf von
   `/code-review` (Payload enthält `tool_input.skill`, `transcript_path`).
   `/code-review` läuft als geforkter Hintergrund-Agent; seine internen Tool-Aufrufe
   (`ReportFindings`) liegen im Subagent-Transcript und tauchten im Hook-Log der
   Hauptsession nicht auf. Das Ende des Reviews kommt als `task-notification`.
   Transcript-Format: `message.content[]` mit `type: tool_use`, `name`, `input`;
   die `task-notification` steht als `queue-operation`-Eintrag mit Top-Level-`content`. Konsequenz: Trigger sind `ReportFindings`, Agent
   `discovery-reviewer` und der Abschluss-Hinweis eines `/code-review`-Agents.
2. **Discovery in separatem Kontext (entschieden):** Subagent
   `.claude/agents/discovery-reviewer.md`. Die Blindheit ist eine Anweisung, keine
   technische Sperre; der Agent bekommt den Index nicht übergeben. Die Findings
   gehen anschließend in `review-failure-analysis`.
3. **Verhältnis zu `common-pitfalls/` (entschieden):** bleibt getrennt; Prinzipien
   dürfen darauf verweisen (siehe Seed `error-codes-statt-message`).
4. **Index-Pflege (entschieden):** von Hand gepflegt, `scripts/check_principles.py`
   prüft, dass jedes Prinzip im Index steht. Der Validator läuft in `.husky/pre-push`,
   damit verlinkte Umsetzungsstellen nicht unbemerkt verschwinden.
