# Review-Prinzipien Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

<!-- MAX_LINES_IGNORE: generated implementation plan (task-by-task), kept as one file for traceability -->

**Goal:** Ein Repo-Register von Review-Prinzipien mit Operationalisierungsstatus, ein validierender Check dafür, ein blindes Discovery-Review samt Fehleranalyse danach und Hooks, die diese Analyse nach einem Review auslösen.

**Architecture:** Prinzipien sind Markdown-Dateien unter `Docs/documentation/strategy/process/review/principles/`. Ein stdlib-only Python-Skript (`scripts/check_principles.py`) validiert sie, inklusive der Existenz der verlinkten Umsetzungsstellen, und erzeugt die Compliance-Checkliste. Zwei Skills und ein Subagent tragen den Prozess; ein Hook-Skript in `.claude/hooks/` stößt die Fehleranalyse nach dem Review an.

**Tech Stack:** Python 3.12 (stdlib, `unittest`), Markdown, Claude-Code-Skills/Agents/Hooks (`.claude/`), Husky.

**Spec:** `Docs/documentation/specs/platform/2026-10-02-review-principles-design.md`

## Global Constraints

- Prinzip-Dateien: `Docs/documentation/strategy/process/review/principles/<slug>.md`, Frontmatter-Keys exakt `slug` und `status`.
- Statuswerte exakt: `observed`, `measurable`, `checked`, `gated`.
- Feldlabels exakt: `**Warum besser:**`, `**Woran messbar:**`, `**Prüfbar durch:**`, `**Gate:**`, `**Belege:**`.
- Belegzeile exakt: `- YYYY-MM-DD · <Fundstelle> · <ein Satz> · discovery|compliance`.
- Ab `checked` muss „Prüfbar durch“, ab `gated` „Gate“ mindestens einen in Backticks stehenden, im Repo existierenden Pfad enthalten.
- Kein Prinzip-Index im Kontext des Discovery-Reviews.
- Keine Skripte außer stdlib; Tests als `unittest`, ausführbar mit `python3 <datei>`.
- Commit-Scope ist die betroffene Komponente (`docs(process)`, `feat(scripts)`, `chore(claude)`), nie die Ticketnummer. Jeder Commit endet mit den Trailern `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` und `Claude-Session: https://claude.ai/code/session_01PptxUEJBWmoQ21ATetPdpF`.
- Arbeit passiert auf dem Branch `docs/review-principles-design` (nicht auf `dev`/`main`).

## Review Focus

1. `gated`/`checked`-Prinzip, dessen Umsetzungsstelle verschoben oder gelöscht wurde: Validator muss fehlschlagen (Task 2).
2. Belegzeile ohne Fundmodus oder mit falschem Format: Validator muss fehlschlagen (Task 2).
3. Neues Prinzip, das nicht im README-Index steht: Validator muss fehlschlagen (Task 2).
4. Stop-Hook darf nach einmaligem Hinweis nicht erneut blockieren (`stop_hook_active`, Task 6).
5. Fehlendes, leeres oder unlesbares Transcript: Hook beendet sich ohne zu blockieren (Task 6).

---

### Task 1: Hook-Spike (Wegwerf)

Klärt offenen Punkt 1 der Spec, bevor Task 6 gebaut wird.

**Files:**

- Modify (temporär, nicht committen): `.claude/settings.local.json`
- Modify: `Docs/documentation/specs/platform/2026-10-02-review-principles-design.md` (Abschnitt „Offene Punkte“, Punkt 1)

**Interfaces:**

- Produces: Antwort auf drei Fragen, die Task 6 voraussetzt: (a) feuert `PostToolUse` mit Matcher `ReportFindings`? (b) feuert `Stop` mit `transcript_path` und `stop_hook_active`? (c) wie sehen `tool_use`-Blöcke im Transcript aus?

- [ ] **Step 1: Logging-Hooks eintragen**

In `.claude/settings.local.json` den Schlüssel `hooks` ergänzen (bestehende Schlüssel erhalten):

```json
"hooks": {
  "PostToolUse": [
    {"matcher": "ReportFindings|Skill|Agent",
     "hooks": [{"type": "command", "command": "cat >> /tmp/hook-spike.log; echo >> /tmp/hook-spike.log"}]}
  ],
  "Stop": [
    {"hooks": [{"type": "command", "command": "cat >> /tmp/hook-spike.log; echo >> /tmp/hook-spike.log"}]}
  ]
}
```

- [ ] **Step 2: Neue Session starten und Review auslösen**

Hooks werden beim Sessionstart gelesen. In einer neuen Session im Repo einen kleinen Diff erzeugen (z. B. einen Tippfehler in einer Doku-Datei) und `/code-review low` ausführen, danach die Session beenden lassen (Stop).

- [ ] **Step 3: Log auswerten**

Run: `grep -o '"tool_name":"[A-Za-z]*"' /tmp/hook-spike.log | sort | uniq -c; grep -c transcript_path /tmp/hook-spike.log; grep -c stop_hook_active /tmp/hook-spike.log`
Expected: `ReportFindings` taucht unter den `tool_name`-Werten auf; `transcript_path` und `stop_hook_active` kommen vor.

Außerdem eine Transcript-Zeile mit einem `tool_use` ansehen:
Run: `python3 -c "import json,sys; p=[json.loads(l) for l in open(sys.argv[1])]; print([b for e in p for b in (e.get('message') or {}).get('content',[]) if isinstance(b,dict) and b.get('type')=='tool_use'][:2])" "$(grep -o '"transcript_path":"[^"]*"' /tmp/hook-spike.log | head -1 | cut -d'"' -f4)"`
Expected: Dicts mit `type`, `name`, `input`.

- [ ] **Step 4: Ergebnis in die Spec schreiben, Wegwerf-Hooks entfernen**

Punkt 1 unter „Offene Punkte“ der Spec ersetzen durch das Ergebnis (greift `ReportFindings`: ja/nein; Transcript-Format wie angenommen: ja/nein, sonst Abweichung). `hooks` aus `.claude/settings.local.json` wieder entfernen und `rm /tmp/hook-spike.log`.

Falls `ReportFindings` **nicht** feuert: Task 6 lässt den `PostToolUse`-Eintrag weg und nutzt nur den Stop-Hook. Falls das Transcript-Format abweicht: `iter_tool_uses` in Task 6 entsprechend anpassen.

- [ ] **Step 5: Commit**

```bash
git add Docs/documentation/specs/platform/2026-10-02-review-principles-design.md
git commit -m "docs(process): record hook spike result for review principles"
```

---

### Task 2: Validator `check_principles.py`

**Files:**

- Create: `scripts/check_principles.py`
- Test: `scripts/check_principles_test.py`

**Interfaces:**

- Produces:
  - `parse(path: Path) -> Principle` mit Feldern `path`, `slug`, `status`, `fields: dict[str, str]`
  - `validate(p: Principle, root: Path) -> list[str]` (Fehlertexte, leer = ok)
  - `load_all(principles_dir: Path) -> list[Principle]` (ohne `README.md`, `template.md`)
  - `check_index(principles: list[Principle], readme: Path) -> list[str]`
  - `checklist(principles: list[Principle]) -> str` (nur Status ≠ `gated`)
  - CLI: `python3 scripts/check_principles.py` (Exit 1 bei Fehlern), `--checklist` (druckt Checkliste)

- [ ] **Step 1: Failing Tests schreiben**

`scripts/check_principles_test.py`:

```python
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_principles as cp

GOOD_EVIDENCE = "- 2026-10-02 · PR #1 · Ein Satz. · discovery"


def render(slug, status, warum="Weil es sonst bricht.", messbar="", pruefbar="", gate="",
           belege=(GOOD_EVIDENCE,)):
    return (
        f"---\nslug: {slug}\nstatus: {status}\n---\n# Titel\n"
        f"**Warum besser:** {warum}\n**Woran messbar:** {messbar}\n"
        f"**Prüfbar durch:** {pruefbar}\n**Gate:** {gate}\n**Belege:**\n"
        + "\n".join(belege) + "\n"
    )


class CheckPrinciplesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.dir = self.root / "principles"
        self.dir.mkdir()
        (self.root / "real_check.py").write_text("", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, slug, **kwargs):
        status = kwargs.pop("status", "observed")
        path = self.dir / f"{slug}.md"
        path.write_text(render(slug, status, **kwargs), encoding="utf-8")
        return cp.parse(path)

    def test_valid_observed_passes(self):
        self.assertEqual(cp.validate(self.write("a"), self.root), [])

    def test_slug_must_match_filename(self):
        p = self.write("a")
        p.slug = "other"
        self.assertTrue(any("slug" in e for e in cp.validate(p, self.root)))

    def test_invalid_status_fails(self):
        errors = cp.validate(self.write("a", status="done"), self.root)
        self.assertTrue(any("status" in e for e in errors))

    def test_measurable_requires_messbar(self):
        errors = cp.validate(self.write("a", status="measurable"), self.root)
        self.assertTrue(any("Woran messbar" in e for e in errors))

    def test_checked_requires_existing_path(self):
        p = self.write("a", status="checked", messbar="x", pruefbar="`gone.py`")
        self.assertTrue(any("Prüfbar durch" in e for e in cp.validate(p, self.root)))
        p = self.write("a", status="checked", messbar="x", pruefbar="`real_check.py`")
        self.assertEqual(cp.validate(p, self.root), [])

    def test_gated_requires_existing_gate_path(self):
        p = self.write("a", status="gated", messbar="x", pruefbar="`real_check.py`", gate="`moved.sh`")
        self.assertTrue(any("Gate" in e for e in cp.validate(p, self.root)))
        p = self.write("a", status="gated", messbar="x", pruefbar="`real_check.py`", gate="`real_check.py`")
        self.assertEqual(cp.validate(p, self.root), [])

    def test_evidence_format_enforced(self):
        p = self.write("a", belege=("- 2026-10-02 · PR #1 · Satz ohne Modus",))
        self.assertTrue(any("Beleg" in e for e in cp.validate(p, self.root)))

    def test_requires_at_least_one_evidence(self):
        p = self.write("a", belege=())
        self.assertTrue(any("Belege" in e for e in cp.validate(p, self.root)))

    def test_index_must_list_every_slug(self):
        p = self.write("a")
        readme = self.dir / "README.md"
        readme.write_text("# Index\n", encoding="utf-8")
        self.assertTrue(cp.check_index([p], readme))
        readme.write_text("# Index\n- [a](a.md)\n", encoding="utf-8")
        self.assertEqual(cp.check_index([p], readme), [])

    def test_load_all_skips_readme_and_template(self):
        self.write("a")
        (self.dir / "README.md").write_text("x", encoding="utf-8")
        (self.dir / "template.md").write_text("x", encoding="utf-8")
        self.assertEqual([p.slug for p in cp.load_all(self.dir)], ["a"])

    def test_checklist_excludes_gated(self):
        a = self.write("a", warum="Grund A.")
        g = self.write("g", status="gated", messbar="x", pruefbar="`real_check.py`", gate="`real_check.py`")
        out = cp.checklist([a, g])
        self.assertIn("a (observed): Grund A.", out)
        self.assertNotIn("g (gated)", out)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Test laufen lassen, Fehlschlag prüfen**

Run: `python3 scripts/check_principles_test.py`
Expected: FAIL mit `ModuleNotFoundError: No module named 'check_principles'`.

- [ ] **Step 3: Implementierung**

`scripts/check_principles.py`:

```python
#!/usr/bin/env python3
"""Validate review principle files under Docs/documentation/strategy/process/review/principles/.

Usage:
    python3 scripts/check_principles.py              # validate, exit 1 on errors
    python3 scripts/check_principles.py --checklist  # print compliance checklist
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

STATUSES = ("observed", "measurable", "checked", "gated")
RANK = {status: index for index, status in enumerate(STATUSES)}
FIELDS = ("Warum besser", "Woran messbar", "Prüfbar durch", "Gate", "Belege")
FIELD_RE = re.compile(r"^\*\*(" + "|".join(FIELDS) + r"):\*\*\s*(.*)$")
EVIDENCE_RE = re.compile(r"^- \d{4}-\d{2}-\d{2} · .+ · .+ · (discovery|compliance)$")
SKIP = {"README.md", "template.md"}
REPO_ROOT = Path(__file__).resolve().parent.parent
PRINCIPLES_DIR = REPO_ROOT / "Docs" / "documentation" / "principles"


@dataclass
class Principle:
    path: Path
    slug: str = ""
    status: str = ""
    fields: dict[str, str] = field(default_factory=dict)


def parse(path: Path) -> Principle:
    principle = Principle(path=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    body_start = 0
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                body_start = index + 1
                break
            key, _, value = lines[index].partition(":")
            if key.strip() == "slug":
                principle.slug = value.strip()
            elif key.strip() == "status":
                principle.status = value.strip()
    current = None
    for line in lines[body_start:]:
        match = FIELD_RE.match(line)
        if match:
            current = match.group(1)
            principle.fields[current] = match.group(2).strip()
        elif current:
            principle.fields[current] = (principle.fields[current] + "\n" + line).strip()
    return principle


def _referenced_path_exists(text: str, root: Path) -> bool:
    for token in re.findall(r"`([^`]+)`", text):
        relative = token.split("#")[0].strip()
        if relative and (root / relative).exists():
            return True
    return False


def validate(principle: Principle, root: Path) -> list[str]:
    name = principle.path.name
    errors: list[str] = []
    if principle.slug != principle.path.stem:
        errors.append(f"{name}: slug '{principle.slug}' does not match filename")
    if principle.status not in RANK:
        errors.append(f"{name}: invalid status '{principle.status}'")
        return errors
    rank = RANK[principle.status]
    fields = principle.fields
    if not fields.get("Warum besser"):
        errors.append(f"{name}: 'Warum besser' is empty")
    evidence = [line.strip() for line in fields.get("Belege", "").splitlines() if line.strip()]
    if not evidence:
        errors.append(f"{name}: 'Belege' needs at least one entry")
    for line in evidence:
        if not EVIDENCE_RE.match(line):
            errors.append(f"{name}: malformed Beleg line: {line!r}")
    if rank >= RANK["measurable"] and not fields.get("Woran messbar"):
        errors.append(f"{name}: status {principle.status} requires 'Woran messbar'")
    if rank >= RANK["checked"] and not _referenced_path_exists(fields.get("Prüfbar durch", ""), root):
        errors.append(f"{name}: status {principle.status} requires an existing path in 'Prüfbar durch'")
    if rank >= RANK["gated"] and not _referenced_path_exists(fields.get("Gate", ""), root):
        errors.append(f"{name}: status gated requires an existing path in 'Gate'")
    return errors


def load_all(principles_dir: Path) -> list[Principle]:
    return [parse(p) for p in sorted(principles_dir.glob("*.md")) if p.name not in SKIP]


def check_index(principles: list[Principle], readme: Path) -> list[str]:
    text = readme.read_text(encoding="utf-8") if readme.exists() else ""
    return [f"README.md: missing index entry for '{p.slug}'" for p in principles if f"{p.slug}.md" not in text]


def checklist(principles: list[Principle]) -> str:
    lines = []
    for p in principles:
        if p.status == "gated":
            continue
        warum = p.fields.get("Warum besser", "").splitlines()[0] if p.fields.get("Warum besser") else ""
        lines.append(f"- {p.slug} ({p.status}): {warum}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    principles = load_all(PRINCIPLES_DIR)
    if "--checklist" in argv:
        print(checklist(principles))
        return 0
    errors: list[str] = []
    for principle in principles:
        errors.extend(validate(principle, REPO_ROOT))
    errors.extend(check_index(principles, PRINCIPLES_DIR / "README.md"))
    for error in errors:
        print(error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

- [ ] **Step 4: Tests laufen lassen**

Run: `python3 scripts/check_principles_test.py`
Expected: `Ran 11 tests ... OK`

- [ ] **Step 5: Commit**

```bash
git add scripts/check_principles.py scripts/check_principles_test.py
git commit -m "feat(scripts): add review principle validator"
```

---

### Task 3: Register-Gerüst und zwei Seed-Prinzipien

**Files:**

- Create: `Docs/documentation/strategy/process/review/principles/template.md`
- Create: `Docs/documentation/strategy/process/review/principles/README.md`
- Create: `Docs/documentation/strategy/process/review/principles/component-folder-structure.md`
- Create: `Docs/documentation/strategy/process/review/principles/error-codes-statt-message.md`

**Interfaces:**

- Consumes: `scripts/check_principles.py` aus Task 2.
- Produces: Das Register mit zwei Beispielen auf verschiedenen Stufen (`gated`, `observed`).

Die Seeds sind echte, bereits dokumentierte Regeln (`AGENTS.md` §5/§6). Ihre Belege sind ehrlich als Seed gekennzeichnet; es werden keine PRs erfunden.

- [ ] **Step 1: Gate-Fundstellen verifizieren**

Run: `ls App/Frontend/scripts/check-component-structure.js App/Backend/scripts/check_project_structure.py .husky/pre-push && grep -n "lint" App/Backend/Makefile | head`
Expected: Alle drei Dateien existieren; das Makefile enthält ein `lint`-Target. Fehlt eine Datei, im Seed den tatsächlichen Pfad eintragen.

- [ ] **Step 2: Template anlegen**

`Docs/documentation/strategy/process/review/principles/template.md`:

```markdown
---
slug: kurzer-slug-in-kebab-case
status: observed
---
# Titel als Aussage

**Warum besser:** Wirkung, die ohne das Prinzip ausbleibt.
**Woran messbar:** Messgröße oder Prüffrage (leer solange `observed`).
**Prüfbar durch:** Ab `checked`: Pfad in Backticks, z. B. `scripts/beispiel.py`.
**Gate:** Ab `gated`: Pfad in Backticks, an dem blockiert wird.
**Belege:**
- YYYY-MM-DD · PR/Commit/Session · ein Satz · discovery
```

- [ ] **Step 3: Seed `component-folder-structure` (gated)**

`Docs/documentation/strategy/process/review/principles/component-folder-structure.md`:

```markdown
---
slug: component-folder-structure
status: gated
---
# Jede UI-Komponente liegt in einem eigenen, benannten Ordner mit Barrel

**Warum besser:** Einheitliche Orte machen Komponenten, Tests und Styles auffindbar und Importe stabil; Abweichungen häufen sich sonst unbemerkt.
**Woran messbar:** Anzahl der Verstöße gegen die Regeln FE-1..6 / BE-1..3 in `Docs/documentation/architecture/project-structure.md` ist 0.
**Prüfbar durch:** `App/Frontend/scripts/check-component-structure.js` (Frontend), `App/Backend/scripts/check_project_structure.py` (Backend)
**Gate:** `.husky/pre-push` (ruft `npm run lint` bzw. `make lint` auf)
**Belege:**
- 2026-10-02 · Docs/documentation/architecture/project-structure.md · Bereits dokumentierte und gegatete Regel (Seed). · compliance
```

- [ ] **Step 4: Seed `error-codes-statt-message` (observed)**

`Docs/documentation/strategy/process/review/principles/error-codes-statt-message.md`:

```markdown
---
slug: error-codes-statt-message
status: observed
---
# Fehler werden über `error_code` übersetzt, nie über die Backend-Message

**Warum besser:** Rohe Backend-Meldungen leaken englischen Text an Nutzer und koppeln die UI an Freitext; Codes sind stabil und übersetzbar.
**Woran messbar:**
**Prüfbar durch:**
**Gate:**
**Belege:**
- 2026-10-02 · .agents/AGENTS.md §5 · Regel ist dokumentiert, aber noch nicht automatisch geprüft (Seed). · compliance
- 2026-10-02 · Docs/documentation/common-pitfalls/frontend-api/raw-error-passthrough.md · Wiederkehrende Stolperfalle. · compliance
```

- [ ] **Step 5: README-Index anlegen**

`Docs/documentation/strategy/process/review/principles/README.md`:

```markdown
# Review-Prinzipien

Warum Code nach einem Review besser ist, woran man das misst und wo es geprüft wird.
Design: `Docs/documentation/specs/platform/2026-10-02-review-principles-design.md`.

Neues Prinzip: `template.md` kopieren, in die Tabelle eintragen,
`python3 scripts/check_principles.py` ausführen.

| Prinzip | Status | Belege |
|---|---|---|
| [component-folder-structure](component-folder-structure.md) | gated | 1 |
| [error-codes-statt-message](error-codes-statt-message.md) | observed | 2 |
```

- [ ] **Step 6: Validator laufen lassen**

Run: `python3 scripts/check_principles.py; echo "exit=$?"`
Expected: keine Ausgabe, `exit=0`

- [ ] **Step 7: Commit**

```bash
git add Docs/documentation/strategy/process/review/principles
git commit -m "docs(process): add review principles register with two seed principles"
```

---

### Task 4: Skills für Fehleranalyse und Compliance-Review

**Files:**

- Create: `.claude/skills/review-failure-analysis/SKILL.md`
- Create: `.claude/skills/compliance-review/SKILL.md`

**Interfaces:**

- Consumes: Validator und `--checklist` aus Task 2, Register aus Task 3.
- Produces: Skill-Namen `review-failure-analysis` (wird vom Hook in Task 6 per Name erkannt) und `compliance-review`.

- [ ] **Step 1: Skill `review-failure-analysis`**

`.claude/skills/review-failure-analysis/SKILL.md`:

```markdown
---
name: review-failure-analysis
description: Runs after a code review has produced findings. For each finding, determines why the fix is better, how "better" can be measured and checked, and records it in the review principles register. Use right after ReportFindings or a discovery-reviewer run, never before the review.
---

# Review failure analysis

Läuft **nach** dem Review, nie davor. Das Review selbst bleibt blind
(`.claude/agents/discovery-reviewer.md`). Design:
`Docs/documentation/specs/platform/2026-10-02-review-principles-design.md`.

Gibt es keine Findings, nichts erfassen und beenden.

## Ablauf

1. Prinzipien lesen: `Docs/documentation/strategy/process/review/principles/README.md` und die Dateien der
   Prinzipien, die thematisch passen könnten.
2. Für **jedes** Finding drei Fragen beantworten (nicht den Diff beschreiben):
   - Warum ist der Code nach der Korrektur besser?
   - Woran lässt sich „besser“ messen?
   - Wie wird das prüfbar (Lint-Regel, Strukturcheck, Test, Metrik)?
3. Genau einen Vorschlag je Finding machen:
   - **Beleg anhängen** an ein bestehendes Prinzip (Zeile im Belegformat).
   - **Neues Prinzip** als Entwurf mit Status `observed` (aus `template.md`).
   - **Status voranbringen**, falls Messgröße oder Check jetzt konkret benennbar ist
     (`measurable`/`checked` setzen und Pfad der Umsetzungsstelle eintragen).
   - **Gate-Lücke:** Trifft das Finding ein `gated`-Prinzip, als Beleg vermerken
     und darauf hinweisen, dass das Gate nicht vollständig greift.
4. Die Vorschläge gesammelt dem Maintainer zeigen und **auf Bestätigung warten**.
   Nichts ohne Bestätigung ändern.
5. Nach der Bestätigung: Dateien ändern, Beleg-Anzahl und Status im
   `README.md`-Index nachziehen, dann `python3 scripts/check_principles.py`
   ausführen. Fehler beheben, bevor etwas committet wird.

## Belegformat

`- YYYY-MM-DD · <PR/Commit/Session> · <ein Satz: warum besser> · discovery`

Fundmodus `discovery` für blind gefundene Probleme, `compliance` für Funde einer
bewussten Prüfung gegen bekannte Prinzipien.

## Regeln

- Prinzipien beschreiben das **Warum**, nicht den Diff.
- Keine Prinzipien oder Belege erfinden; nur belegen, was das Review wirklich fand.
- Ein Prinzip nie auf `checked`/`gated` setzen, ohne dass die verlinkte Umsetzungsstelle
  existiert (der Validator prüft das).
```

- [ ] **Step 2: Skill `compliance-review`**

`.claude/skills/compliance-review/SKILL.md`:

```markdown
---
name: compliance-review
description: Informed review of a diff against the known, not-yet-gated review principles. Use on request or before releases; the default blind review is the discovery-reviewer agent.
---

# Compliance-Review

Prüft einen Diff gegen die bekannten Prinzipien. Das ist **nicht** der
Standard-Review (der ist blind, `.claude/agents/discovery-reviewer.md`). Läuft
Discovery ebenfalls, kommt Discovery zuerst.

## Ablauf

1. Checkliste erzeugen: `python3 scripts/check_principles.py --checklist`
   (enthält nur Prinzipien mit Status ≠ `gated`; die gegateten prüft das Gate).
2. Den Diff (`git diff origin/dev...HEAD`) Punkt für Punkt gegen die Checkliste
   prüfen. Zu jedem Verstoß die Fundstelle (Datei:Zeile) nennen.
3. Danach `review-failure-analysis` ausführen. Belege dieses Reviews bekommen den
   Fundmodus `compliance`.
```

- [ ] **Step 3: Checkliste testen**

Run: `python3 scripts/check_principles.py --checklist`
Expected: `- error-codes-statt-message (observed): Rohe Backend-Meldungen leaken englischen Text an Nutzer und koppeln die UI an Freitext; Codes sind stabil und übersetzbar.` und **keine** Zeile für `component-folder-structure`.

- [ ] **Step 4: Commit**

```bash
git add .claude/skills/review-failure-analysis .claude/skills/compliance-review
git commit -m "chore(claude): add review failure analysis and compliance review skills"
```

---

### Task 5: Subagent `discovery-reviewer`

**Files:**

- Create: `.claude/agents/discovery-reviewer.md`

**Interfaces:**

- Produces: Subagent-Typ `discovery-reviewer` (wird vom Hook in Task 6 als Review erkannt).

Die Blindheit ist eine Anweisung, keine technische Sperre; der Agent hat bewusst keine Skills und bekommt den Index nicht übergeben.

- [ ] **Step 1: Agent anlegen**

`.claude/agents/discovery-reviewer.md`:

```markdown
---
name: discovery-reviewer
description: Blind code review that finds problems without knowledge of the project's review principles register. Use for the standard discovery review of a diff or PR; afterwards run the review-failure-analysis skill.
tools: Read, Grep, Glob, Bash
---

Du reviewst den dir übergebenen Diff (Standard: `git diff origin/dev...HEAD`).

Blind-Regel: Lies **nicht** `Docs/documentation/strategy/process/review/principles/` und nicht
`.claude/skills/review-failure-analysis` oder `.claude/skills/compliance-review`.
Ziel ist, auch Probleme zu finden, für die es noch kein bekanntes Prinzip gibt.
`CLAUDE.md` und `.agents/AGENTS.md` gelten wie immer.

Berichte jedes Problem so:

- **Ort:** `datei:zeile`
- **Problem:** was ist falsch oder riskant
- **Warum schlechter:** konkrete Wirkung gegenüber der besseren Lösung
- **Korrektur:** der Vorschlag

Nenne keine Prinzipnamen und ordne nichts zu; das passiert danach in der
Fehleranalyse. Keine Findings erfinden: Findest du nichts, sag das.
```

- [ ] **Step 2: Commit**

```bash
git add .claude/agents/discovery-reviewer.md
git commit -m "chore(claude): add blind discovery-reviewer agent"
```

---

### Task 6: Hooks, die die Fehleranalyse nach dem Review auslösen

**Files:**

- Create: `.claude/hooks/review_analysis.py`
- Test: `.claude/hooks/review_analysis_test.py`
- Modify: `.claude/settings.json`

**Interfaces:**

- Consumes: Spike-Ergebnis aus Task 1 (Transcript-Format, ob `ReportFindings` feuert), Skill-Name `review-failure-analysis`, Agent-Typ `discovery-reviewer`.
- Produces: `python3 .claude/hooks/review_analysis.py post-findings|stop`; Funktionen `analysis_pending(transcript: Path) -> bool`, `post_findings(payload: dict) -> dict`, `stop(payload: dict) -> dict | None`.

- [ ] **Step 1: Failing Tests schreiben**

`.claude/hooks/review_analysis_test.py`:

```python
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_analysis as ra


def tool_use(name, **tool_input):
    return {"message": {"content": [{"type": "tool_use", "name": name, "input": tool_input}]}}


class ReviewAnalysisTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def transcript(self, *entries):
        path = self.dir / "t.jsonl"
        path.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")
        return path

    def test_pending_after_report_findings(self):
        self.assertTrue(ra.analysis_pending(self.transcript(tool_use("ReportFindings"))))

    def test_pending_after_discovery_agent(self):
        t = self.transcript(tool_use("Agent", subagent_type="discovery-reviewer"))
        self.assertTrue(ra.analysis_pending(t))

    def test_not_pending_after_analysis_skill(self):
        t = self.transcript(tool_use("ReportFindings"),
                            tool_use("Skill", skill="review-failure-analysis"))
        self.assertFalse(ra.analysis_pending(t))

    def test_new_review_after_analysis_is_pending_again(self):
        t = self.transcript(tool_use("ReportFindings"),
                            tool_use("Skill", skill="review-failure-analysis"),
                            tool_use("ReportFindings"))
        self.assertTrue(ra.analysis_pending(t))

    def test_no_review_not_pending(self):
        self.assertFalse(ra.analysis_pending(self.transcript(tool_use("Bash", command="ls"))))

    def test_missing_transcript_not_pending(self):
        self.assertFalse(ra.analysis_pending(self.dir / "nope.jsonl"))

    def test_garbage_lines_ignored(self):
        path = self.dir / "t.jsonl"
        path.write_text("not json\n\n" + json.dumps(tool_use("ReportFindings")) + "\n", encoding="utf-8")
        self.assertTrue(ra.analysis_pending(path))

    def test_stop_blocks_once_when_pending(self):
        t = self.transcript(tool_use("ReportFindings"))
        result = ra.stop({"transcript_path": str(t)})
        self.assertEqual(result["decision"], "block")
        self.assertIn("review-failure-analysis", result["reason"])

    def test_stop_does_not_loop(self):
        t = self.transcript(tool_use("ReportFindings"))
        self.assertIsNone(ra.stop({"transcript_path": str(t), "stop_hook_active": True}))

    def test_stop_without_transcript_path_allows(self):
        self.assertIsNone(ra.stop({}))

    def test_post_findings_adds_context(self):
        out = ra.post_findings({})
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        self.assertIn("review-failure-analysis", out["hookSpecificOutput"]["additionalContext"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Test laufen lassen, Fehlschlag prüfen**

Run: `python3 .claude/hooks/review_analysis_test.py`
Expected: FAIL mit `ModuleNotFoundError: No module named 'review_analysis'`.

- [ ] **Step 3: Implementierung**

`.claude/hooks/review_analysis.py`:

```python
#!/usr/bin/env python3
"""Hooks that trigger the post-review failure analysis.

Design: Docs/documentation/specs/platform/2026-10-02-review-principles-design.md, section 4.
Never injects the principle index: the review itself must stay blind.

Usage (as a Claude Code hook command):
    review_analysis.py post-findings   # PostToolUse on ReportFindings
    review_analysis.py stop            # Stop
"""
from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path

ANALYSIS_SKILL = "review-failure-analysis"
REVIEW_AGENT = "discovery-reviewer"
MESSAGE = (
    "Review abgeschlossen. Starte jetzt die Fehleranalyse mit dem Skill "
    f"`{ANALYSIS_SKILL}`: je Finding klären, warum die Korrektur besser ist, wie man "
    "das misst und prüfbar macht, und dem Maintainer Vorschläge zur Bestätigung zeigen."
)


def iter_tool_uses(transcript: Path) -> Iterator[tuple[str, dict]]:
    try:
        lines = transcript.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        content = (entry.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                yield block.get("name", ""), block.get("input") or {}


def analysis_pending(transcript: Path) -> bool:
    pending = False
    for name, tool_input in iter_tool_uses(transcript):
        if name == "ReportFindings" or (name == "Agent" and tool_input.get("subagent_type") == REVIEW_AGENT):
            pending = True
        elif name == "Skill" and tool_input.get("skill") == ANALYSIS_SKILL:
            pending = False
    return pending


def post_findings(_payload: dict) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": MESSAGE}}


def stop(payload: dict) -> dict | None:
    if payload.get("stop_hook_active"):
        return None
    transcript_path = payload.get("transcript_path")
    if not transcript_path or not analysis_pending(Path(transcript_path)):
        return None
    return {"decision": "block", "reason": MESSAGE}


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) > 1 else ""
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    handler = {"post-findings": post_findings, "stop": stop}.get(mode)
    result = handler(payload) if handler else None
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
```

- [ ] **Step 4: Tests laufen lassen**

Run: `python3 .claude/hooks/review_analysis_test.py`
Expected: `Ran 11 tests ... OK`

- [ ] **Step 5: Hooks in `.claude/settings.json` eintragen**

Prüfen, dass die Datei versioniert ist: `git ls-files .claude/settings.json` (muss den Pfad ausgeben). Dann im bestehenden JSON den Schlüssel `hooks` neben `permissions` und `enabledPlugins` ergänzen:

```json
"hooks": {
  "PostToolUse": [
    {
      "matcher": "ReportFindings",
      "hooks": [
        {"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/review_analysis.py\" post-findings"}
      ]
    }
  ],
  "Stop": [
    {
      "hooks": [
        {"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/review_analysis.py\" stop"}
      ]
    }
  ]
}
```

Hat der Spike (Task 1) gezeigt, dass `ReportFindings` nicht feuert, den `PostToolUse`-Eintrag weglassen.

- [ ] **Step 6: Hook-Skript manuell prüfen**

Run: `echo '{}' | python3 .claude/hooks/review_analysis.py post-findings; echo '{"stop_hook_active":true}' | python3 .claude/hooks/review_analysis.py stop; echo "exit=$?"`
Expected: eine JSON-Zeile mit `hookSpecificOutput`, danach keine Ausgabe vom Stop-Aufruf und `exit=0`.

- [ ] **Step 7: Commit**

```bash
git add .claude/hooks .claude/settings.json
git commit -m "feat(claude): trigger review failure analysis via hooks"
```

---

### Task 7: Verdrahtung und Abschluss

**Files:**

- Modify: `CLAUDE.md`
- Modify: `.husky/pre-push`
- Modify: `Docs/documentation/specs/platform/2026-10-02-review-principles-design.md`

**Interfaces:**

- Consumes: alles aus Tasks 1–6.

- [ ] **Step 1: Abschnitt in `CLAUDE.md` ergänzen**

Nach dem Abschnitt „Task-specific playbooks“ einfügen:

```markdown
## Review principles

`Docs/documentation/strategy/process/review/principles/` hält fest, **warum** Review-Feedback gegeben wurde (verletztes Prinzip), woran man „besser“ misst und wo es geprüft/gegatet wird. Standard-Review ist blind (Agent `discovery-reviewer`); danach läuft der Skill `review-failure-analysis`. Compliance-Review (`compliance-review`) nur auf Wunsch. Design: `Docs/documentation/specs/platform/2026-10-02-review-principles-design.md`.
```

- [ ] **Step 2: Validator in den pre-push-Hook aufnehmen**

Das hält die verlinkten Umsetzungsstellen ehrlich (verschobene Datei → Push schlägt fehl). In `.husky/pre-push` vor dem `cd App/Backend`-Block einfügen:

```sh
python3 scripts/check_principles.py || exit 1
```

Run: `python3 scripts/check_principles.py && echo ok`
Expected: `ok`

- [ ] **Step 3: Spec-Status aktualisieren**

In der Spec „Status: Entwurf zur Review“ ersetzen durch „Status: Umgesetzt (siehe Plan `2026-10-02-review-principles-plan.md`)“ und die offenen Punkte 2–4 mit der gewählten Lösung füllen: Subagent `discovery-reviewer` (Blindheit per Anweisung); `common-pitfalls/` bleibt getrennt und wird von Prinzipien nur verlinkt; Index von Hand gepflegt, Konsistenz vom Validator geprüft.

- [ ] **Step 4: Gesamtlauf**

Run: `python3 scripts/check_principles_test.py && python3 .claude/hooks/review_analysis_test.py && python3 scripts/check_principles.py && echo ALL-OK`
Expected: beide Testläufe `OK`, am Ende `ALL-OK`.

- [ ] **Step 5: Commit**

```bash
git add CLAUDE.md .husky/pre-push Docs/documentation/specs/platform/2026-10-02-review-principles-design.md
git commit -m "docs(process): wire review principles into CLAUDE.md and pre-push"
```
