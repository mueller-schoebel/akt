# Lightweight CI for Feature to dev PRs

Workflow: `.github/workflows/pr-dev-checks.yml` (name `PR Checks (dev)`), introduced with AT-246.

## Decision (relation to AT-203 and AT-219)

- **AT-203** removed the full suite from regular feature to `dev` PRs because it was too slow and expensive per PR. The `dev` to `main` release PR still runs everything.
- **AT-219** re-enabled the full suite only for Dependabot PRs into `dev` (the `gate` job in `tests.yml`). Since #946 they get a scoped suite chosen from the changed manifests instead (see [ci-minutes-budget.md](ci-minutes-budget.md)).
- That left feature to `dev` PRs protected only by the husky pre-push hook, which can be bypassed (`--no-verify`, other clients).
- **AT-246** adds a separate, cheap workflow with the same static checks as the pre-push hook plus the structure and translation gates. It does not bring back the AT-203 costs: no unit tests, no Postgres, no build, no E2E, no Lighthouse (see [lighthouse-gate.md](lighthouse-gate.md)).
- **#73** adds the unit tests of the changed modules, in `tests.yml` (see [Unit tests of the changed modules](#unit-tests-of-the-changed-modules)).

Dependabot PRs are skipped here because they get their (scoped) suite from `tests.yml`; only the edge config job also runs for them, so that updated images pass its tests. Draft PRs skip the check jobs and get a failing `PR Fast Check` ("draft, not checked", #946); `ready_for_review` re-runs them.

The job `Read draft state` reads the draft flag live from the API (#192), not from the event payload. A push followed by "ready for review" within seconds can create a push run that still says "draft", gets the newer check suite and cancels the ready run. With the live state that run checks the PR instead of failing it. If the state cannot be read, `PR Fast Check` fails.

## What runs

After `Read draft state`, four jobs run in parallel, then an aggregator.

| Job                                         | Commands                                                                                                                                                                                           |
| ------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend Lint, Structure & Types            | `npm run lint` (eslint, fallow audit, `lint:structure`, `lint:arch`), `npm run lint:i18n`, `npm run type-check`                                                                                    |
| Backend Lint, Structure & Principles        | `scripts/check_principles.py`, `scripts/sync_skills.py --check` (#58), `scripts/ci/check_skills.py` (#43), `scripts/ci/check_workflow_hardening.py` (AT-247), `scripts/ci/check_make_target_drift.py` (AT-315), `make lint` (ruff, mypy, bandit, pydocstyle, file lengths, `check_project_structure.py`, `check_architecture_boundaries.py`), `check_error_code_*`, `check_translation_catalog.py` |
| Backup Encryption Script Tests             | `apt-get install age`, `App/scripts/backup_encryption_test.sh` with `REQUIRE_AGE=1` (#913; stubbed docker, no Postgres/systemd; includes [the backup check](../../database/backup-check.md)); `App/scripts/ops/host_report_test.sh` ([host report](../../../security/monitoring/host-report.md)) |
| Edge Config (Caddyfile, prod compose)       | Only if `App/Caddyfile`, `App/docker-compose*.yml`, `App/vector/`, `App/scripts/check_prod_compose.sh` or `App/scripts/ops/security_log_*` changed: `App/scripts/check_prod_compose.sh` (ports, edge network, log redaction, `caddy validate` with the pinned prod image; #1070) and `App/scripts/ops/security_log_test.sh` ([security event log](../../../security/monitoring/security-event-log.md)) |
| `PR Fast Check` (aggregator)                | Fails if the draft state is unknown, the PR is a draft, or any job failed or was cancelled; `skipped` counts as passed.                                                                                                                           |

Not included on purpose: docs link checks, secret scan, security audits, integration and E2E. These stay in the `dev` to `main` run.

## Unit tests of the changed modules

They run in `tests.yml` and count for `CI Status Check`. `scripts/ci/pr_tests.py` selects them from the diff:

| Changed files | Tests |
|---|---|
| `app/features/<module>/` in the backend | that module and every module that imports it directly |
| anything else in `App/Backend` (core, migrations, requirements) | whole backend suite |
| `src/screens/` in the frontend | `vitest --changed`: every test that imports a changed file |
| anything else in `App/Frontend` (shared code, components, locales, config) | whole frontend suite, in shards |
| `App/CustomerPWA/src/` | customer PWA suite |
| `Docs/`, `.agents/`, `.claude/`, Markdown in the root, `App/scripts/`, `scripts/` without `scripts/ci/` | none; for the PII inventory `app/core/anonymize` |
| everything else (workflows, lockfile, new folders), or an unreadable diff | all three suites |

The selection has no coverage gate and can miss an indirect effect between modules. The weekly full run on `dev` and the release PR run everything. To run everything on a branch: `gh workflow run tests.yml --ref <branch>`.

## Runtime budget

- **Target: under 5 minutes wall-clock** per PR run; each job has `timeout-minutes: 5`.
- Local `pre-push` hook (#79): the quick Python checks run first, then frontend lint, type-check and backend `make lint` in parallel, about 20 s on a 12-core box (about 57 s one after another). On a cold CI runner, dependency install (npm ci, pip install) is a large part of each job.
- Rule: if a step threatens the budget, move it to `tests.yml` rather than raising the budget. Never add a test suite, database service or build to this workflow without revisiting AT-203.

## Required check for dev (AT-241)

- Stable check name: **`PR Fast Check`** (job id `pr-fast-check`). Do not rename it without updating branch protection.
- There is deliberately no workflow-level `paths:` filter: a skipped workflow would leave a required check pending forever.
- The aggregator uses `if: always()`, so it reports even when the jobs are skipped (Dependabot, drafts).
- Branch protection is not configured by this change; AT-241 owns that decision. Note for AT-241: Dependabot PRs get `PR Fast Check` (the other jobs skipped; Edge Config runs and can fail it) plus `CI Status Check` over their scoped suite.

## Local equivalents

```bash
npm run --prefix App/Frontend lint && npm run --prefix App/Frontend lint:i18n && npm run --prefix App/Frontend type-check
python3 scripts/check_principles.py
cd App/Backend && make lint
```
