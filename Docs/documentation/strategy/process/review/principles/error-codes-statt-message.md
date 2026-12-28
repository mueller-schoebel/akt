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
