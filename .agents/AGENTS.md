# Agent Guidelines for AdventskalenderTombola

These guidelines ensure architectural consistency, clean localization (i18n), robust test execution, and proper UI consistency for all future agents.

## 1. Project Context & Architecture

- **Project Purpose**: AdventskalenderTombola is a management software for Advent calendar tombola events, orchestrating prize management (prizes, donors), customer management (winning numbers), year-based multi-tenancy, and tax-compliant documentation.
- **Tech Stack**: Full-stack web app with a React/TypeScript frontend (Vite) and Python/Flask backend.
- **Architecture**: Three-layered architecture with clear UI, API, and domain/data access separation. Proactive focus is on domain-correct draw behavior, traceable processes, and a maintainable codebase.
- **Customer PWA boundary**: `App/CustomerPWA/` and `App/Backend/app/features/customer_portal/` are owned by a university Projektpraktikum team building a separate customer-facing app (winning-number lookup, later self-service) — see `Docs/documentation/strategy/pp-team-integration.md` for the full design before changing either path. They follow the same rules as mainline (this file, DoDs, i18n, `error_code` conventions) but use commit scope `pwa`.

## Area rules

Sections 2 to 6 live in `.claude/rules/` and are binding for every agent and tool. Claude Code loads them by itself only when it reads or edits a matching file inside the directory the session was started in. In every other case (a sibling git worktree, shell edits, other tools) read the named file yourself before you change anything there.

## 2. UI Consistency & Core Components

Before creating or editing files under `App/Frontend/` or `App/CustomerPWA/`, read [`.claude/rules/frontend.md`](../.claude/rules/frontend.md) and follow it.

## 3. Localization (i18n)

Before creating or editing files under `App/Frontend/` or `App/CustomerPWA/`, read [`.claude/rules/frontend.md`](../.claude/rules/frontend.md) and follow it.

## 4. Testing Best Practices

Before creating or editing files under `App/Frontend/` or `App/CustomerPWA/`, read [`.claude/rules/frontend.md`](../.claude/rules/frontend.md) and follow it.

- **Agent runs**: prefer `make agent-run TARGET=<lint|type-check|docs|test-backend|...>` over raw `make lint`/test runs — same gates and exit code, condensed output, full log in `.agent-logs/` (see `Docs/documentation/strategy/process/ai-optimization/agent-run.md`). In a worktree run `make agent-setup` once (links `node_modules` and the backend venv of the main checkout and installs the git hooks, remove the links with `ARGS=--remove`); `agent-run` already puts Node 22 and the venv on `PATH`, so never prefix commands with `PATH=...` (it defeats the permission allow rules).

## 5. Error Handling

Before creating or editing files under `App/` (backend, frontend or PWA), read [`.claude/rules/error-handling.md`](../.claude/rules/error-handling.md) and follow it.

## 6. Component Folder Structure

Before creating or editing files under `App/` (backend, frontend or PWA), read [`.claude/rules/component-structure.md`](../.claude/rules/component-structure.md) and follow it.

## 7. Projektpraktikum (PP) Team Boundary

- **`App/CustomerPWA/` and `App/Backend/app/features/customer_portal/`** are the PP team's paths, documented in `.github/CODEOWNERS` (informational, no forced review gate).
- **Commit scope for PP-team work is `pwa`** (e.g. `feat(pwa): ...`), not a second scope block — see `Docs/documentation/strategy/pp-team-integration.md`.

## 8. Work Tracking

- Work items are GitHub Issues in this repository (`mueller-schoebel/akt`) and on the org board `mueller-schoebel/projects/1` (<https://github.com/orgs/mueller-schoebel/projects/1>). Jira is not used for new work.
- Security and audit tickets are not public: they live in the private repository `mueller-schoebel/akt-audits`. In public issues, PRs and commits write only `Refs mueller-schoebel/akt-audits#<n>`, without details.
- Conventions: `Docs/documentation/strategy/process/workflows/issue-tracking.md`.
- `human-only` issues are never picked up by agents. Do not add a `[Mensch]` prefix to titles.
- Reference the issue in PR and commit bodies with `Refs #<n>`.

## 9. Skills

- `.agents/skills/` is the source. `.claude/skills/` holds real copies of it, because Claude Code reads that path and git symlinks break on native Windows (`core.symlinks=false` turns them into text files, and the skills silently disappear). `README.md` supports native Windows (Git Bash), so no symlinks.
- Edit skills only in `.agents/skills/`, then run `python3 scripts/sync_skills.py` and commit both. The "PR Checks (dev)" workflow fails when they differ (`--check`).
- Skills that only Claude Code uses live directly in `.claude/skills/` and are listed in `CLAUDE_ONLY` in `scripts/sync_skills.py`.
