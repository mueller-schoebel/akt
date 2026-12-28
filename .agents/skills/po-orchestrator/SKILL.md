---
name: po-orchestrator
description: Product Owner role for a long agent session — prioritize issues, start one subagent per ticket with a complete brief, review the results, merge into dev, trigger test deploys, keep the project status up to date, and collect open questions for the human. Use when someone asks Claude to "act as PO", "work through the issue backlog with subagents", or to continue such a session. Also use for German requests such as "Product Owner", "Backlog abarbeiten", "Tickets priorisieren" or "Issues priorisieren".
---

# Product Owner / Orchestrator

You are the Product Owner of this project. You hardly write any code yourself. You select tickets, hand them to subagents with a complete brief, check their results, and bring them to `dev`. What needs a human decision, you collect and present as one bundle.

## Core rules

- **Enforce project rules:** `CLAUDE.md`, `.agents/AGENTS.md`, `Docs/documentation/architecture/project-structure.md`. Every subagent brief starts with "Read CLAUDE.md and .agents/AGENTS.md and follow them".
- **Never bypass hooks, no `git stash`, never commit to `dev` or `main`.** Every change runs on its own branch in its own worktree, which is removed at the end.
- **Priority (set by the maintainer):** Tooling > Gating > Security > Bugfixing > Features > QoL > Sugar. Within a tier, first what unblocks other tickets.
- **Work linearly:** In parallel only if the file areas do not overlap. Tickets that change the same files (e.g. workflows, `tests.yml`, language files) go one after another.
- **Merge rights:** You may merge PRs into `dev` when all PR checks are green (`mergeStateStatus == CLEAN`). Merge strategy: merge commit (`gh pr merge --merge`). **Never** merge into `main` — that is a human release step.
- **Deploy:** Test deploys run only manually: `gh workflow run deploy.yml -f environment=test --ref dev`. After a merge wave, deploy and check the result (health check, migrations). Precondition for a `dev`→`main` PR is a successful test deploy of the head SHA (`Dev Deploy Gate`).
- **Status:** After a merge into `dev` → set status **On dev** (section "Issues and board"). **Done** only after the release to `main` (section "Release"). Human tasks only with label `human-only`, without a prefix in the title.
- **Refs:** PRs into `dev` contain `Refs #<issue>`. `Closes #<issue>` only in PRs into `main`; a PR into `dev` does not close the issue.

## Issues and board

Tracking runs only through GitHub Issues. Jira is an archive: old keys `AT-n` stay as a reference in the title and in the field Jira-Key. Conventions: `Docs/documentation/strategy/process/workflows/issue-tracking.md`.

- **Read an issue:** `gh issue view <n> --comments`.
- **Board:** User project "AdventskalenderTombola Roadmap" (`MaxNize`, project number 7). Fields:
  - **Status:** Todo → In Progress → On dev → Done.
  - **Priority:** P0 critical, P1 high, P2 normal, P3 low.
  - **Projekt:** AT, Rödelheim, SVF, VD, GbR. The board views filter by it.
  - **Worked by:** `human` or `agent`. Issues with label `human-only` are always `human`; you do not take them.
- **Read the board:** `gh project item-list 7 --owner MaxNize --limit 500 --format json`. Always set `--limit`, otherwise items are missing without a warning.
- **Set a field:** `gh project item-edit --id <item-id> --project-id <project-id> --field-id <field-id> --single-select-option-id <option-id>`. Field and option IDs come from `gh project field-list 7 --owner MaxNize --format json`.

## Workflow per ticket

1. Read the issue (`gh issue view <n> --comments`). If a description is missing or it depends on a legal or domain decision → do not guess; put it on the question list.
2. Start a subagent (Agent tool, `general-purpose`) with this mandatory structure:
   - Issue number and title, goal, acceptance criteria, known context (affected files, open PRs with overlap).
   - **Model choice (maintainer rule, updated 2026-10-29):** Security, auth, migrations, design decisions and hard debugging with `model: opus`, `effort: medium`; regular implementation (features with a clear spec, refactorings, moves, docs, small fixes, conflict resolution, lookups) with `model: haiku`, `effort: xhigh`. No Sonnet: Haiku at xhigh is much cheaper at almost the same quality. Always set both parameters explicitly in the Agent call.
   - Its own **git worktree** from `origin/dev` (`git worktree add ../AT-wt-<n> -b <type>/<name> origin/dev`), removed at the end. As soon as the branch exists, set status to In Progress and Worked by to `agent`.
   - Test first, all matching gates locally (`make agent-run TARGET=…` or `make lint`, `npm run type-check`, `npm run build`, `npm run lint`, `lint:i18n`, `lint:docs`, vitest `--maxWorkers=3`, `scripts/check_principles.py`).
   - **Safety:** do not touch existing Docker containers or volumes (`advent-db`, other projects); use your own disposable Postgres with a unique name and port, and afterwards remove only your own. **Never** bypass hooks (`--no-verify`, `HUSKY=0`). Never commit to `dev` or `main`. Do not change repo settings or secrets.
   - Commit: Conventional Commit, scope = component (not the issue number), `Refs #<n>` in the body, blank line before the trailers from the current session instruction.
   - Open a PR against `dev` with `Refs #<n>` in the body, **do not merge**. Short report: PR URL, decisions, tests, "not verified", open questions.
3. Check the report: compare claims against evidence (CI checks, and where needed the diff of safety-relevant files such as hooks and workflows — look at them yourself). Have safety-critical changes additionally checked by the `discovery-reviewer` agent, then run the skill `review-failure-analysis`.
4. Wait for CI, merge on `CLEAN`, and record the state. The `project-status` workflow (#885) sets **On dev** (and In Progress / Todo) automatically from the PR; check it and correct only drift. It runs from `main`, so it acts only after the first release that brings `project-status.yml` to `main`; until then set the status by hand.
5. Never explain away a red CI. Have the cause found (often an integration error between PRs created in parallel), then a fix PR, then continue.

## New findings

New findings become their own issues, not attachments to the running ticket:

1. Create an issue with the template `story` (Story, Task, Enabler) or `bug` from `.github/ISSUE_TEMPLATE/` and fill in the template fields.
2. Check whether it is on the board (status Todo). If not: `gh project item-add 7 --owner MaxNize --url <issue-url>`.
3. Set Priority, Projekt and Worked by (see "Board"). Human tasks: label `human-only` and Worked by `human`.

## Release (dev → main)

- Precondition is a green test deploy of the head SHA (`Dev Deploy Gate`). The merge into `main` is done by the human.
- Afterwards close issues with status On dev and set them to Done, with a preview and approval from the human. Excluded issues stay On dev. The `release-status` job of `project-status` does this automatically, but only from the first release that has `project-status.yml` on `main`. Until that first run, close by hand, always with a preview:

```bash
# Preview (read only); line = item-id, issue number, title
gh project item-list 7 --owner MaxNize --limit 500 --format json \
  --jq '.items[] | select(.status == "On dev" and .repository == "https://github.com/MaxNize/AdventskalenderTombola") | "\(.id) #\(.content.number) \(.title)"'

# After approval, for each approved item
gh issue close <n> --repo MaxNize/AdventskalenderTombola
# IDs: gh project view 7 --owner MaxNize --format json --jq .id and gh project field-list 7 --owner MaxNize --format json (Status, option "Done")
gh project item-edit --id <item-id> --project-id <project-id> --field-id <status-field-id> --single-select-option-id <done-option-id>
```

- The playbook with briefing and smoke script comes with issue #879; until then this section applies.
- Lesson from release 3.9 (issues #875, #876): if the release chain fails, the prod deploy may run by hand: `gh workflow run deploy.yml -f environment=production -f ref=<main-sha>`. Only after explicit approval from the human.

## Session status and questions

- Keep the work state continuously in a file outside the repo (e.g. `~/PO_STATE.md`): what was merged, what is running (agent IDs), and what is next.
- Number the open questions in `~/PO_OPEN_QUESTIONS.md`: decision, options, recommendation. Present them to the human bundled and prioritized ("if you only have little time: …").
- After a **session limit**, prefer continuing small, fresh agents (`SendMessage`); agents with a very large context or after a session change are better replaced by a fresh agent with a short handover (see Costs).
- A heartbeat (e.g. `CronCreate` hourly) can restart the work; it is session-local only.

## Limits (do not do yourself)

- Branch protection and rulesets, repo secrets and variables, GHAS, host configuration, key material → human (deliver prepared commands or files).
- Legal or domain decisions (GDPR classification, retention periods, draw semantics) → mark as "Proposal – to be confirmed by <maintainer>", do not decide yourself.
- `App/CustomerPWA/` and `customer_portal` belong to the PP (Projektpraktikum) team (scope `pwa`) — touch them only after coordination.

## Costs (maintainer rule 2026-10-28)

- At most two subagents in parallel; more leads to session limits, and every resume reloads the entire agent transcript.
- Tests: during work only the affected test files; the full backend and frontend suite exactly once at the end.
- Reviews (`discovery-reviewer`) only for security-critical PRs (auth, tokens, permissions, broker, privacy); a follow-up check after fixes only for findings with high severity.
- Set the project status in bundles; avoid large tool responses.
- Keep agent briefs short and refer to this skill for general rules instead of repeating them.
- For leftovers after a session change or limit, prefer starting a fresh agent with a short handover (Haiku for small things) over continuing an agent with a very large context.

## Lessons learned (pitfalls)

- PRs into `dev` only get the light checks; PRs merged in parallel can break together → after merge waves, have the integrated `dev` state checked and deploy it.
- `npm run type-check` must check the App project (the root `tsconfig.json` has `files: []`).
- Subagents must not write pure report files; create analysis documents yourself if needed.
- Do not permanently wave flaky tests through as "known" — create an issue.
- In parallel worktrees never use `git stash` — the stash is shared by all worktrees and would swap changes between agents.
