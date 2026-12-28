# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

AdventskalenderTombola — full-stack management software for Advent calendar raffle (tombola) events: prize/donor management, customer & winning-number tracking, a constraint-based draw algorithm, year-based multi-tenancy, and tax-compliant reporting.

- **Frontend**: React 19 + TypeScript + Vite + Ant Design 5 (`App/Frontend`)
- **Backend**: Flask 3 + SQLAlchemy 2 + JWT (`App/Backend`)
- **Tests**: Vitest (frontend), Pytest (backend)
- **Customer PWA** (`App/CustomerPWA`, `App/Backend/app/features/customer_portal/`): a separate, additive customer-facing app being built by a university Projektpraktikum team — own package, own commit scope (`pwa`), own `CODEOWNERS` entry. See `Docs/documentation/strategy/pp-team-integration.md` for the full design before touching either path.

See `README.md` for setup and `Docs/` for architecture, guides, and Definition-of-Done checklists.

## Project conventions

@.agents/AGENTS.md

## Ticket state (GitHub Projects)

Tickets must always reflect the real state of their work, not just sit at "In Progress" indefinitely. The status is the Status field on the org board [`mueller-schoebel`, project 1](https://github.com/orgs/mueller-schoebel/projects/1). The rules are in `Docs/documentation/strategy/process/workflows/issue-tracking.md`:

- A ticket moves to **On dev** once its PR merges into `dev` — the fix exists and is ready for verification, but hasn't shipped to production yet.
- A ticket only moves to **Done** once its change reaches `main` — merging `dev` into `main` is a deliberate release step a human takes, never something to do or assume as part of closing out a PR review or ticket transition.
- Issues live in `mueller-schoebel/akt`. Security and audit tickets live in the private repository `mueller-schoebel/akt-audits`; refer to them in public places only as `Refs mueller-schoebel/akt-audits#<n>`, without details. `human-only` issues are never picked up by agents.
- Development goes only through pull requests into `dev`; never commit to `dev` or `main`.
- When reviewing or merging a PR, check whether its linked issue's status matches reality and set it if not — don't leave merged work sitting at "In Progress".

## Task-specific playbooks

`.agents/skills/<name>/SKILL.md` and `.github/agents/skills/**` contain detailed, task-specific playbooks (e.g. adding a backend endpoint, i18n workflow, extracting atomic components, docstring guides). Check whether one matches the current task and follow it before improvising.

`.github/agents/roles/*.prompt.md` describe role-specific expectations (backend-engineer, frontend-engineer, qa-engineer, documentation-writer, commit-message-writer).

## Review principles

`Docs/documentation/strategy/process/review/principles/` hält fest, **warum** Review-Feedback gegeben wurde (verletztes Prinzip), woran man „besser“ misst und wo es geprüft/gegatet wird. Standard-Review ist blind (Agent `discovery-reviewer`); danach läuft der Skill `review-failure-analysis`. Compliance-Review (`compliance-review`) nur auf Wunsch. Design: `Docs/documentation/specs/platform/2026-10-02-review-principles-design.md`.
