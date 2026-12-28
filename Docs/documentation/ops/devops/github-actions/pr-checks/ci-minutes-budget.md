# CI minutes budget (issue #946)

The private repository has 2,000 GitHub-hosted Actions minutes per month (free quota, per the PO,
not taken from the billing page). November 2026 used far more than that. This page records the
baseline, what #946 changed, the expected effect, and how to measure it.

## Measure

```bash
make ci-minutes MONTH=2026-11            # Markdown tables
make ci-minutes MONTH=2026-11 ARGS=--json
```

`scripts/ci/ci_minutes_report.py` only reads (`gh api` GET). For every run created in the month
(UTC, all attempts) it adds up the jobs, each rounded up to whole minutes as GitHub bills them.
Skipped jobs, zero-length jobs and jobs on a `self-hosted` runner count 0. GitHub's dynamic
workflows (Dependabot Updates, Copilot review) are left out because they do not use the quota.
Sources:

| Source | Meaning |
|---|---|
| `dependabot` | actor or head branch is Dependabot |
| `release-pr` | pull request into `main`; when the API gives no PR data, a same-repo `dev` head branch |
| `feature-pr` | any other pull request |
| `nightly` | `workflow_dispatch` by `github-actions[bot]` (started by nightly-full.yml) |
| `manual` | any other `workflow_dispatch` |
| `schedule`, `push`, `other` | by event |

A failed API call is retried once, then skipped and listed under WARNING. The total is then a
lower bound and the exit code is 1. A full month takes about 6 minutes to collect. GitHub's billing page stays the
authority.

## Baseline November 2026 (measured)

Measured with the script on 2026-12-03:

| Workflow | Minutes | Runs | of which Dependabot |
|---|---:|---:|---:|
| CI Pipeline (tests.yml) | 2,563 | 104 | 1,608 |
| PR Checks (dev) | 339 | 91 | 33 |
| Security Scans | 124 | 101 | 33 |
| Lighthouse CI | 23 | 7 | 0 |
| Dependabot Auto-Merge | 22 | 98 | 22 |
| everything else | 25 | | 0 |
| **Total** | **3,096** | | **1,696** |

CI Pipeline by source: Dependabot 1,608 (33 runs at ~48 min), release PR 461, manual dispatch 376,
feature PRs 116 (gate and CI Status Check only, ~2 min per run).

The first count by the PO gave about 4,450 minutes. It counted every job, skipped ones included,
as at least one minute. CodeQL is the clearest case: 100 runs, all skipped (private repository),
counted as 100 minutes there and 0 here. Skipped jobs never get a runner, so this page uses 3,096
as the baseline. Either way November was over the quota.

`nightly-full.yml` had no run in November because it was not on `main` yet. Once it is there it
costs about 140 hosted minutes a run: about 77 for the dispatched `tests.yml` and up to about 60
for its own hosted job, which polls until the suite is done.

## What #946 changed

1. `.github/dependabot.yml`: monthly instead of weekly. At most 2 open npm PRs, 1 pip PR and 1
   GitHub Actions PR, all grouped as before. `rebase-strategy: disabled`. Before, every change on
   `dev` rebased every open Dependabot PR and re-ran its CI. `dev` does not require up-to-date
   branches, so a rebase is only needed on a real conflict. Then comment `@dependabot rebase` on
   the PR. The ignore rules are unchanged.
2. `tests.yml` `gate`: Dependabot PRs into `dev` get a scoped suite chosen from the diff
   (`git diff --name-only --no-renames -z` of the PR merge commit), not the full suite. The decision
   and the job lists live in `scripts/ci/ci_scope.py` (tested):

   | Changed files | Jobs |
   |---|---|
   | npm manifests / root `package-lock.json` only | quick-checks, docs-validation, frontend-tests (plus a frontend production build), customer-pwa-tests (incl. its build), security-checks |
   | `App/Backend/requirements*.txt` only | quick-checks, docs-validation, backend-tests (plus a `flask run` + `/health` boot check), security-checks, migration-checks |
   | `.github/workflows/**` only | workflow-checks (hardening, rulesets, make-target drift) |
   | anything else, mixed, or diff unreadable | full suite |

   The gate reports `scope` and lists the scoped jobs in `scoped-jobs`. `CI Status Check`
   (`release_gate.py ci-status`) fails closed: a missing, invalid or contradictory `scope` /
   `scoped-jobs` output fails, a scoped list must match `ci_scope.SCOPED_JOBS` for its scope, and a
   listed job that is skipped, fails or is cancelled fails.
   `Full Suite Verified` still needs `run-full-suite == 'true'`. The full suite stays mandatory for
   PRs into `main`, manual dispatches and nightly-full.

   Residual risk of the scoped suites: they skip the integration tests and Playwright E2E. A
   dependency bump that only breaks those can reach `dev` (patch updates auto-merge) and is caught
   at the latest by the weekly nightly or the full suite of the release PR, never in a release.
3. Security Scans: no change in behaviour. On pull requests it already ran only gitleaks, which is
   a required check on `dev`. pip-audit, Bandit, npm audit (dev) and Trivy run on schedule and
   dispatch. The production npm and pip audits and the Docker/Trivy checks also run in the full
   suite of every release PR.
4. `nightly-full.yml`: weekly (Sundays 01:23 UTC) instead of daily, for now. `nightly-full` in
   `.github/audit-register.yml` has `max_age_days` and `gate_max_age_days` of 8 instead of 2. Go
   back to daily once the audit runner (`AUDIT_RUNNER`, #933) carries the polling job or the
   repository is public.

   **Tracking note:** when the schedule goes back to daily, set `nightly-full` in
   `.github/audit-register.yml` back from 8 to 2 days (`max_age_days` and `gate_max_age_days`) in
   the same PR, and the expectation in `scripts/ci/audit_watchdog_test.py`. Otherwise the watchdog
   and the release audit gate accept a nightly that is a week old.
5. Smaller items: draft PRs skip the three PR Checks (dev) jobs, and `PR Fast Check` fails with
   "draft, not checked" so a draft never shows green (`ready_for_review` re-runs everything).
   Lighthouse cancels superseded runs. Dependabot Auto-Merge only triggers on PRs into `dev` and
   cancels superseded runs.

## Expected effect (estimate, not yet measured)

Baseline: November, measured. After: an estimate for a typical month. Measure December and January
with `make ci-minutes` and fill in the last column.

| Measure | Nov measured | Expected after (estimate) | Measured after |
|---|---:|---:|---|
| Dependabot CI Pipeline runs (1, 2) | 1,608 | ~150 (about 5 runs at ~30 min scoped) | open |
| Dependabot side runs (PR Checks, Security Scans, Auto-Merge) (1, 5) | 88 | ~15 | open |
| Security Scans on PRs (3) | 124 total | unchanged | open |
| nightly-full, daily vs weekly (4) | 0 (not on main yet) | ~600 weekly instead of ~4,200 daily | open |
| Drafts, concurrency (5) | n/a | small, under 50 | open |

Expected total: about 3,096 − 1,530 + 600 (nightly, new) ≈ **2,150 minutes**. That is near the
quota but not yet clearly below it. What closes the gap, from cheap to expensive:

- Fewer manual full-suite dispatches (376 in November). A green weekly nightly on the release
  head, or an ancestor of it, replaces most of them (release-playbook.md, section d).
- Move the nightly polling job off hosted runners: set `AUDIT_RUNNER` (#933), or end the poll by
  having a `workflow_run` trigger report the result. Either one saves about 260 minutes a month.
- Fewer pushes to an open release PR. Each push runs the full suite again (461 minutes in 7 runs
  in November).

## Rule of thumb

- One full suite costs about 50 to 77 hosted minutes, about 3 % of the monthly quota. Anything that
  starts it automatically (schedule, Dependabot, a bot rebase) has to be counted by month: daily
  costs about 1,500 to 2,300.
- A job is billed at whole minutes, so ten 5-second jobs cost 10 minutes. Skipped jobs cost
  nothing.
- New automatic triggers: estimate runs per month × minutes per run before merging. Check the month
  with `make ci-minutes MONTH=YYYY-MM`.
