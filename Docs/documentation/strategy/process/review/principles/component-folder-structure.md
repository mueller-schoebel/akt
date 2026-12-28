---
slug: component-folder-structure
status: gated
---
# Jede UI-Komponente liegt in einem eigenen, benannten Ordner mit Barrel

**Warum besser:** Einheitliche Orte machen Komponenten, Tests und Styles auffindbar und Importe stabil; Abweichungen häufen sich sonst unbemerkt.
**Woran messbar:** Anzahl der Verstöße gegen die Regeln FE-1..7 / BE-1..3 in `Docs/documentation/architecture/project-structure.md` außerhalb der Ausnahmeliste `App/Frontend/scripts/component-structure-exceptions.json` ist 0; die Ausnahmeliste wird kleiner, nie größer.
**Prüfbar durch:** `App/Frontend/scripts/check-component-structure.js` (Frontend), `App/Backend/scripts/check_project_structure.py` (Backend)
**Gate:** `.husky/pre-push` (ruft `npm run lint` bzw. `make lint` auf; darin `lint:structure` mit `App/Frontend/scripts/check-component-structure.js` und dessen Tests `App/Frontend/scripts/check-component-structure.test.mjs`)
**Belege:**

- 2026-10-02 · Docs/documentation/architecture/project-structure.md · Bereits dokumentierte und gegatete Regel (Seed). · compliance
- 2026-10-22 · Docs/documentation/strategy/process/review/audit-reports/archive/2026-10-22-tech-debt-trial-2.md · Gate-Loch (F-4 in Trial 2, F-3 in Trial 1): flache UI-Dateien in Komponentenordnern passierten lint:structure bei grünem Gate; FE-7 auf alle Komponentenordner ausgeweitet in #780 · discovery
