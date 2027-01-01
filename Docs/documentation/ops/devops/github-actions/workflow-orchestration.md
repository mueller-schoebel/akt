# Workflow Orchestration & Gates

> **Hinweis (Repo `mueller-schoebel/akt`):** Das Deploy wird im privaten Betriebsrepo ausgeführt (Übergangslösung `deploy-from-public`); dieses Repo enthält keinen Deploy-Workflow (nur `.github/deploy.yml.template`) und keinen Self-hosted-Runner. Beschriebene Deploy-Schritte laufen dort.

<!-- MAX_LINES_IGNORE: detailed CI/Release/Deploy troubleshooting reference -->

How CI, Release, and Deploy workflows coordinate with dependency gates.

## Overview

AdventskalenderTombola uses **workflow orchestration gates** to ensure code quality before deployment:

```text
┌─────────────────────────────────────────────────────┐
│ Push to main                                        │
└────────────────────┬────────────────────────────────┘
                     │
        ┌────────────▼────────────┐
        │   CI Pipeline runs      │ (tests.yml)
        │  ├─ quick-checks        │
        │  ├─ frontend-shards     │
        │  ├─ frontend-tests      │
        │  ├─ backend-tests       │
        │  ├─ security-checks     │
        │  ├─ integration-tests   │
        │  └─ ci-status (gate)    │
        └────────────┬────────────┘
                     │
          ┌──────────┴──────────┐
          │ All tests pass?    │
          │ ci-status: success │
          └──────────┬──────────┘
                     │
        ┌────────────┴─────────────┐
        │ workflow_run: completed  │
        └────────┬─────────────┬───┘
                 │             │
      ┌──────────▼──┐   ┌──────▼──────┐
      │ Release     │   │ Deploy      │
      │ (parallel)  │   │ (parallel)  │
      └─────────────┘   └─────────────┘
```

## Workflow Files

| File          | Trigger                       | Purpose                | Depends On |
| ------------- | ----------------------------- | ---------------------- | ---------- |
| `tests.yml`   | Push to `main`, `dev`         | Run all checks         | (none)     |
| `nightly-full.yml` | daily 01:23 UTC (`main`), manual | Dispatch `tests.yml` on dev; red/green tracking issue (#903) | `tests.yml` |
| `pr-dev-checks.yml` | PR into `dev` | Fast static checks (AT-246) | (none) |
| `release.yml` | `workflow_run` from tests.yml | Create releases & tags | CI success |
| `project-status.yml` | PR into `dev`; `workflow_run` of Release (semantic); manual | Project board status (AT-276) | `PROJECT_TOKEN` |
| `deploy.yml`  | `workflow_run` from tests.yml | Deploy to production   | CI success |
| `migration-checks.yml` | `workflow_call` from tests.yml | Alembic heads, drift, up/down | (none) |
| `deploy.yml`  | `workflow_dispatch` (manual)  | Deploy to test         | (none)     |
| `main-deploy-gate.yml` | PR into `main`   | Require a test deploy  | (none)     |
| `trend-report.yml` | weekly (Mon 06:43 UTC, `main`), manual | Trend report, report only (AT-304) | artifacts of other runs |

Deploy safety nets (backup, health check, rollback): [deploy-hardening.md](deploy-gate/deploy-hardening.md).

Test deploys are manual only and PRs into `main` need a successful test deploy of their head commit, see [deploy-gate/dev-deploy-gate.md](deploy-gate/dev-deploy-gate.md).

## The Gate: `ci-status` Job

The `ci-status` job aggregates all test results and acts as a **"green light" gate**:

```yaml
# In tests.yml
ci-status:
  name: CI Status Check
  runs-on: ubuntu-latest
  needs: [quick-checks, frontend-tests, backend-tests, security-checks, integration-tests]
  if: always() # Run even if some jobs fail
  steps:
    - name: Check all jobs status
      run: |
        if [[ "${{ needs.quick-checks.result }}" == "failure" ]] || ...
          exit 1  # Fails if ANY upstream job failed
        fi
        echo "✅ All checks passed!"
```

**Key behavior:**

- Only succeeds if **all** upstream jobs pass
- Provides **single point of reference** for CI health
- Simplifies downstream job dependencies
- A `cancelled` upstream job (e.g. timeout) also fails the gate, via a separate `Fail on cancelled jobs` step (AT-249)

### Soft-gate policy (AT-249)

No check in `tests.yml` may be silently non-blocking:

- **`continue-on-error: true`** is only allowed with an inline comment giving the justification and a ticket. Currently there is none (the docs link check is blocking).
- **`pip-audit --ignore-vuln`** needs an inline comment `# expires YYYY-MM-DD, Ticket #<n>` (for a private ticket `Refs mueller-schoebel/akt-audits#<n>`) and must be removed once the date passes or a fix exists. Currently there are two: CVE-2026-137940 (Pillow, no fix available, not reachable), expires 2027-01-31, #1162; and GHSA-g75f-g53v-794x (bleach, no fix available, not reachable), expires 2027-01-31, Refs mueller-schoebel/akt-audits#127. (CVE-2026-4539 was dropped: not in `requirements.txt`, no findings without it.)
- **Codecov upload** fails the job when `CODECOV_TOKEN` is available; without a token (forks, dependabot) it stays best-effort.
- **Backend coverage** is a global `--cov-fail-under` threshold, not diff-based. The target value is a team decision.
- `npm run type-check` is identical to `tsc --noEmit` and is what CI runs.

## `workflow_run` Trigger

Release and Deploy use `workflow_run` to gate on CI completion:

```yaml
# In release.yml and deploy.yml
on:
  workflow_run:
    workflows: [CI Pipeline] # Triggers when tests.yml completes
    types: [completed] # Waits for final status
    branches:
      - main
```

**Behavior:**

- Triggers **after** `tests.yml` finishes (pass OR fail)
- Access workflow result via `github.event.workflow_run.conclusion`
- Release runs are **serialized** (see below); Release and Deploy are separate workflows

## Checking out the tested commit

`workflow_run` workflows run on the default branch's latest commit by default, which may be newer than the commit CI tested. Release and Deploy therefore pin the checkout:

```yaml
- uses: actions/checkout@v6
  with:
    ref: ${{ github.event.workflow_run.head_sha }}
```

`deploy.yml` uses `${{ github.event.workflow_run.head_sha || inputs.ref || github.sha }}`: for a manual `workflow_dispatch` the optional `ref` input (SHA, branch or tag, format-validated before checkout) selects the commit, and a `push` to `dev` deploys the pushed commit. The deploy log prints the deployed version and commit SHA. Keep the `actions/checkout` major version aligned with `tests.yml`.

## Release: tag and GitHub release only (AT-248, #102)

`main` is protected without a bypass actor, so nothing pushes commits to it. `release.yml` therefore creates only the `vX.Y.Z` tag and the GitHub release, both with the normal `GITHUB_TOKEN`:

`verify-tested` → `release` (`needs`), and the workflow has `concurrency: group: release-main` (`cancel-in-progress: false`) so two release runs queue instead of racing.

- **One tool**: `semantic-release` (npm, config `.releaserc.json`) derives the version from the Conventional Commits since the last tag, creates the tag on the tested commit (`workflow_run.head_sha`) and publishes the release with the notes. There is no `chore(release)` commit, no changelog file update and no version bump in a `package.json`.
- **Version source**: the tag. The deploy derives the display version from it, so the tag must exist before the production deploy.
- **No release**: without a `feat`, `fix`, `perf`, `revert` or breaking commit since the last tag, the run is green and creates no tag. If `main` has moved past the tested commit, semantic-release also skips; the run for the newer commit releases both.
- **Release notes** are in the GitHub releases, starting with the first automatic release after 3.11.2. `App/Frontend/CHANGELOG.md` ends at 3.10.0 and is no longer updated; 3.11.0 to 3.11.2 have no notes in this repository. The dashboard's "What's new" list is separate and curated by hand (`changelogEntries.ts`).
- **Follow-up workflows**: tags and releases created with `GITHUB_TOKEN` do not trigger `push` or `release` workflows. Anything that follows a release must use `workflow_run` on `Release (semantic)`, as `project-status.yml` does.

## Shared setup actions (#29)

`tests.yml` installs Node and Python through two composite actions: `.github/actions/setup-node` (npm cache, `npm ci`, native bindings) and `.github/actions/setup-python` (pip cache, backend requirements). Every job checks out first, because a local action is read from the workspace. Dependabot watches them through `directories` in `.github/dependabot.yml`; a bump that touches an action gets the full suite.

## Hardening: SHA pins and least privilege (AT-247)

- **Pinned actions**: every `uses:` of a third-party/GitHub action is pinned to a full 40-character commit SHA with the tag as a trailing comment (`uses: actions/checkout@<sha> # v7.0.1`). Local `./` workflows and `docker://...@sha256:` digests are exempt. One version per action across all workflows. For annotated tags, resolve the commit, not the tag object: `gh api repos/<owner>/<repo>/git/ref/tags/<tag>` (if `object.type` is `tag`, follow `git/tags/<sha>` to `.object.sha`). Dependabot's `github-actions` ecosystem (`.github/dependabot.yml`, monthly since #946) keeps SHA + comment up to date.
- **Least privilege**: every workflow starts with a top-level `permissions: contents: read`; jobs that need more declare it themselves (`codeql`: `security-events: write`; `release`: only `contents: write`, only on the release job).
- **No context in `run:`**: `github.event.*`, `inputs.*`, `matrix.*` and `github.base_ref` reach shell scripts only through `env:`, never as inline `${{ }}` (script injection).
- **Guard**: `scripts/ci/check_workflow_hardening.py` (unit tests next to it) fails when a `uses:` (in a workflow or in a composite action under `.github/actions/`) is not SHA-pinned or a workflow lacks a top-level `permissions:`. It also fails when a job needs, directly or not, a job with `always()`, `!cancelled()` or `failure()` but has no such function itself: GitHub then skips it as soon as any earlier job in the chain was skipped (#172). It runs in the `PR Checks (dev)` backend job.
- A permission regression only shows at runtime (a `403 Resource not accessible by integration`): after changing `permissions:`, watch the first real run of the affected workflow.

## Make-target drift (AT-315)

Local and CI run the same commands: `scripts/ci/check_make_target_drift.py` (unit tests next to it, also run in the `pre-push` hook, about 0.2 s) fails when

- a `make` call in a workflow `run:` step, `.husky/*`, a Makefile recipe or a `make ...` code span in the docs names a target that does not exist (`make -C dir`, `cd dir && make` and the step's `working-directory` select the Makefile; docs without a directory match any Makefile),
- a Makefile's `help` output or usage header and its targets disagree, or a target is not in `.PHONY`,
- a workflow calls `ruff`, `mypy`, `bandit`, `pydocstyle`, `pyright`, `pytest`, `flake8`, `eslint` or `tsc` directly instead of through `make`, unless `(workflow, tool)` is in `DIRECT_ALLOWLIST` (each entry carries a reason; allowlist edits are gate-file changes).

Variables (`$(VAR)`, `VAR=x`) are never guessed. It runs in the `PR Checks (dev)` backend job.

## Ratchets (AT-314)

Fixed thresholds (`--cov-fail-under=75` against a real 97 %) leave room to slip unnoticed. `scripts/ci/ratchet.py` compares measured values with the committed `.ratchets/baseline.json` and fails when one gets worse. Coverage runs in the `tests.yml` backend job (full suite, PRs into `main`); allowlist and drift counts run in the `PR Checks (dev)` backend job and in `pre-push`; the eslint warning count runs in the `PR Checks (dev)` frontend job; the a11y violation count runs in the `tests.yml` E2E job. Details and the update procedure: [Ratchets](ratchets/ratchets.md). A weekly [trend report](ratchets/trend-report.md) collects these values with deltas.

## Status Check in Each Workflow

Each downstream workflow explicitly verifies CI passed:

```yaml
steps:
  - name: Check CI pipeline status
    if: github.event.workflow_run.conclusion != 'success'
    run: |
      echo "❌ CI pipeline failed. Aborting release."
      exit 1
```

This prevents accidental deployments if a CI job fails but workflow_run still triggers.

## No "empty green" releases (AT-242)

On `push` to `main` the `gate` job skips the full suite (it already ran on the dev→main PR), so `CI Status Check` is green without having tested anything. A green `workflow_run` alone therefore proves nothing. Two guards:

- **`CI Status Check`** delegates to `scripts/ci/release_gate.py ci-status`: `failure`, `cancelled` and any skipped job are errors, except when `gate` explicitly output `run-full-suite=false` (deliberate skip; only `require-changelog-entry` and the `pr-*-tests` jobs may skip in a full run). A missing gate decision fails.
- **`release.yml` → `verify-tested`** (the release job `needs` it) runs `release_gate.py verify-release`: `github.event.workflow_run.head_sha` must be the merge commit of a merged PR into `main` (`GET /commits/<sha>/pulls`), and that PR's head commit needs a successful `Full Suite Verified` check-run (a job in `tests.yml` that only runs on a PR into `main`, and only when the full suite ran and `CI Status Check` passed) plus a successful `CI Status Check`. The latest run per check name wins, so a later failed, cancelled or unfinished run denies. One exception (issue #106): a skipped `Full Suite Verified` is ignored if `CI Status Check` succeeded in the same workflow run, because `workflow_dispatch` runs always skip it (on purpose: they do not run the changelog check). It neither hides an earlier success nor counts as proof; after a red run it stays denied until `Full Suite Verified` succeeds again. A direct push (no PR) is denied.

Tests: `python -m pytest scripts/ci/release_gate_test.py` (merge with green checks → allow; direct push, skipped-only, cancelled, missing checks → deny; later green dispatch run → still allow).

Limits: this gates the **release** (and any consumer that copies the check). `deploy.yml` is not covered here, and the push to `main` itself can only be blocked by branch protection (AT-241). If `main` moved between PR CI and merge, the merged state is not re-tested; "require branches to be up to date" (AT-241) closes that.

## Scenario Examples

### Scenario 1: PR to `dev` (No Release/Deploy)

```text
1. Push code to dev
2. tests.yml triggers
3. Release/Deploy do NOT trigger (only main branch)
4. Tests results visible in PR checks
✅ Outcome: Code reviewed, no auto-release/deploy
```

### Scenario 2: Push to `main` with Passing Tests

```text
1. Push code to main
2. tests.yml runs all checks → ci-status: success
3. workflow_run triggers release.yml + deploy.yml
4. Both run in parallel (no ordering between them)
5. Release creates GitHub Release + semantic tags
6. Deploy pushes to production via self-hosted runner
✅ Outcome: Code auto-released and deployed
```

### Scenario 3: Push to `main` with Failing Tests

```text
1. Push code to main
2. tests.yml runs → quick-checks FAILS
3. ci-status detects failure → exits with code 1
4. workflow_run still receives "completed" signal
5. Release/Deploy check: github.event.workflow_run.conclusion = 'failure'
6. Both workflows exit early with "❌ CI pipeline failed"
✅ Outcome: No release/deploy happens (safe)
```

## Troubleshooting

### Release/Deploy Didn't Trigger After Push to Main

**Check 1:** Did all tests pass?

- Go to Actions → tests.yml run → See if `ci-status` shows green ✅
- If red ❌, fix the failing test first

**Check 2:** Did you push to `main` branch?

- Release/Deploy only trigger on `main`
- Feature branches only run tests

**Check 3:** Workflow_run timing delay

- `workflow_run` triggers **after** the triggering workflow completes
- Can take 1-2 minutes after `tests.yml` finishes
- Check Actions tab — you should see a new release/deploy run starting

**Check 4:** Secrets / variables missing?

The deploy assembles `Backend/.env` and `Frontend/.env` from **individual** GitHub
secrets and repository variables (AT-170), not from one large blob secret.

- Deploy **secrets** (sensitive, required): `SECRET_KEY`, `JWT_SECRET_KEY`,
  `DATABASE_URL`, `POSTGRES_PASSWORD`, `SUPER_ADMIN_DB_ROLE_PASSWORD`,
  `ADMIN_PASSWORD` (plus optional `DOCKER_NETWORK`, defaults to `proxy-tier`)
- Deploy **variables** (`vars.*`, non-sensitive): `CORS_ORIGINS` and
  `VITE_API_BASE_URL` are **required**; `POSTGRES_USER`, `POSTGRES_DB`,
  `FLASK_APP`, `GUNICORN_BIND/WORKERS/THREADS/TIMEOUT`,
  `JWT_ACCESS_TOKEN_EXPIRES`, `JWT_REFRESH_TOKEN_EXPIRES`, `VITE_API_TIMEOUT`,
  `VITE_APP_NAME` are optional (sane defaults in the workflow)
- `FLASK_ENV` is forced to `production`; `VITE_APP_VERSION` comes from the git tag
- Release needs: `GITHUB_TOKEN` (automatic)
- A missing **required** secret/variable now makes the deploy **fail loudly**
  (it prints which names are missing and exits non-zero)

### Workflow Shows "Waiting for ..."

If Release/Deploy shows status "Waiting for workflow_run from tests.yml":

- This is normal if tests.yml is still running
- Wait for tests.yml to complete (ci-status job)
- Then Release/Deploy should start within 2 minutes

### Manual Trigger Doesn't Work

Deploy supports `workflow_dispatch` (manual trigger):

```bash
# GitHub UI: Actions → Deploy → Run workflow
```

**Note:** Manual deploy skips the CI gate (use only for emergencies).

Release does NOT support manual trigger — use GitHub Releases API or UI instead.

## Related Documentation

- — Self-hosted runner configuration
- [Ratchets](ratchets/ratchets.md) - Baselines that may only improve
- [Testing in CI/CD](../testing-ci-cd.md) — Test coverage, matrix strategies
- [Troubleshooting Workflows](troubleshooting/workflow-execution.md) — Job-level debugging
- — General deployment procedures
