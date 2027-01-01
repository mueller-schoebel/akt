# Security Scanning (AT-250)

Overview of the automated security scans, their thresholds, exceptions and open decisions. Stand: 2026-10-28.

## Scan matrix

| Scan | Where | Trigger | Blocking | Threshold |
| --- | --- | --- | --- | --- |
| Secret scan (gitleaks, full history) | `.github/workflows/security-scans.yml` job `gitleaks` | PR to dev/main, push to main, weekly, manual | yes (own check `Secret Scan (gitleaks)`) | any finding not in `.gitleaks.toml` |
| Bandit | `tests.yml` job `security-checks` | PR to main, dependabot, manual | yes (via `ci-status`) | **low and up** (`-l`, was `-ll`) |
| `npm audit` production | `tests.yml` job `security-checks` | as above | yes | high (unchanged) |
| `pip-audit` | `tests.yml` job `security-checks` | as above | yes | any |
| `pip-audit` + Bandit (scheduled re-run) | `security-scans.yml` job `backend-audit` | weekly (Mon 04:17 UTC, from `main`), manual | scheduled run goes red | as in `security-checks` |
| Docker build + Trivy (scheduled re-run) | `security-scans.yml` job `docker-scan` (calls `docker-checks.yml`) | weekly, manual | scheduled run goes red | as in `docker-checks.yml` |
| `npm audit` incl. dev dependencies | `security-scans.yml` job `npm-audit-dev` | weekly, manual | scheduled run goes red | critical |
| CodeQL (Python, JS/TS) | `.github/workflows/codeql.yml` | PR, push to main, weekly | gated, see below | `security-extended` queries |
| SBOM | not implemented | - | - | belongs in `release.yml` (open PR #569) |
| a11y smoke (axe-core, AT-304) | `tests.yml` job `e2e-tests` | as `security-checks` | yes, via ratchet `a11y_violations` | no new serious/critical rule violation; minor/moderate reported only |
| Semgrep (tenant isolation rules, AT-351) | `pr-dev-checks.yml` job `backend` (`make lint-semgrep`) | PR to dev | yes, via ratchet `semgrep_tenant_findings` | no new finding of a `tenant-*` rule |

Weekly trend report (AT-304): `trend-report.yml` collects coverage, eslint warnings, ratchet values and a11y counts with deltas, see [trend report](../../devops/github-actions/ratchets/trend-report.md).

## Semgrep tenant-isolation rules (AT-351)

Semgrep CE runs in private repositories without a license (decided 2026-10-22). Rules live in `.semgrep/`, one YAML per rule with a same-named `.py` test file (`# ruleid:` / `# ok:` annotations). `make lint-semgrep` (in `App/Backend`) runs the rule self-tests (`cd .semgrep && semgrep --test .`; a dot-directory is skipped when scanned from outside), scans `App/Backend/app` without `*_test.py`/`conftest.py`, and gates the count with the ratchet.

| Rule | Flags | Not flagged |
| --- | --- | --- |
| `tenant-route-without-guard` | `get/post/put/patch/delete` in a `@<ns>.route` class, or an `@app.route` function, without `login_required`, `admin_required`, `super_admin_required`, `customer_account_required`, `feature_permission_required` or `jwt_required` | the public allowlist in the rule file: the 13 public rows of the AT-305 inventory (auth register/login/logout, customer account register/login, demo status/start, customer portal status/calendar/organization/calendar-clock/delivery-methods/vapid-public-key) plus `/health` and `/`. Matched by namespace and path, so `/login` on another namespace is not public |
| `tenant-org-model-default-session` | an org-schema model (`__bind_key__ = "org"`) used via `Model.query` or `db.session.query/get/execute/scalars/add/merge/delete` | the same calls on the org session (`get_current_org_session()`, `get_public_org_session()`), public-schema models |
| `tenant-raw-sql-default-session` | `text()` SQL naming an org table without a schema, executed on `db.session` or a `db.engine` connection (no org `search_path`) | raw SQL on the org session/engine, schema-qualified SQL, SQL on public tables |
| `tenant-year-unscoped-read` | an unfiltered read/delete of a year-scoped model (`Item`, `WinningNumber`, `DeliveryMethod`, `DrawResult`) | any `filter`/`filter_by`/`where`, `session.get`, aggregates |

Model and table lists are copied into the rules; a new org model or table needs a rule update. Baseline 2026-10-28: 0 findings, no suppressions. `App/Backend/scripts/seed.py` would hit the year rule three times (an intended full wipe) and is out of scan scope. Semgrep is hash-locked in `App/Backend/requirements-semgrep.txt` (`make lock`) and installed into its own venv in CI, so its pins cannot shift the app's. Added PR runtime: about 15 s install + 5 s tests and scan. A finding is fixed, or the route is added to the allowlist with a reason in a reviewed PR; `# nosemgrep` is not used.

## Scheduled runs (AT-340)

GitHub starts `schedule:` triggers only from the default branch `main`, so the weekly runs scan `main` and exist only once `security-scans.yml` and `codeql.yml` reached `main` through the regular `dev` -> `main` release. Schedules: `security-scans.yml` Mondays 04:17 UTC (gitleaks, npm audit incl. dev, pip-audit + Bandit, Docker build + Trivy), `codeql.yml` Tuesdays 03:41 UTC (still gated by `CODEQL_ENABLED`). Each job writes its result to the job summary; a red scheduled run is the alert (GitHub notifies the workflow owner). No issues are created and no secrets are used. gitleaks also runs on every PR to `dev`/`main` and on push to `main`.

Check after the release: `gh run list --workflow security-scans.yml --branch main --event schedule` and `gh run list --workflow codeql.yml --branch main`. Manual run: `gh workflow run security-scans.yml --ref main`.

## Repository settings (human, not changed by CI)

These need a repo admin; the commands use the GitHub REST API via `gh`:

1. **Dependabot alerts:** Settings > Code security > Dependabot alerts > Enable, or `gh api -X PUT repos/mueller-schoebel/akt/vulnerability-alerts`. Verify: `gh api repos/mueller-schoebel/akt/dependabot/alerts --jq length` (no 403). Optional security updates: `gh api -X PUT repos/mueller-schoebel/akt/automated-security-fixes`.
2. **Code scanning:** private repo needs GitHub Advanced Security / Code Security (AT-325). Once available, either enable default setup (`gh api -X PATCH repos/mueller-schoebel/akt/code-scanning/default-setup -f state=configured`) **or** use `codeql.yml` (advanced setup) by setting `gh variable set CODEQL_ENABLED --body true` - not both. Verify: `gh api repos/mueller-schoebel/akt/code-scanning/alerts --jq length` (no 403).
3. **Secret scanning + push protection:** Settings > Code security > Secret scanning (and Push protection) > Enable; via API `gh api -X PATCH repos/mueller-schoebel/akt -F 'security_and_analysis[secret_scanning][status]=enabled' -F 'security_and_analysis[secret_scanning_push_protection][status]=enabled'` (plan-dependent for private repos).
4. **Required check:** add `Secret Scan (gitleaks)` as a required status check in the branch protection of `dev` and `main`.

## Measured baseline (2026-10-15)

- **Bandit, all severities, tests excluded:** 0 findings. With `--ignore-nosec`: 4 low findings (B106 x2, B311, B405), all justified `# nosec` (see below).
- **`npm audit` production (`--omit=dev`):** 0 vulnerabilities.
- **`npm audit` incl. dev:** 36 findings (3 low, 4 moderate, 26 high, 3 critical), all in the build/release/docs-tooling chain (`semantic-release`, `concurrently`/`shell-quote`, `markdown-link-check`, `handlebars`, `markdownlint-cli`, vite chain). None ship to production. Making this blocking at `high` or `critical` would turn CI red today.
- **gitleaks, 1492 commits:** 3 findings, all false positives (dev-default Fernet key in `config.py`, a `secret=` example in the PWA spec, a `curl` example with a placeholder bearer token in `TESTDATA_README.md`). Allowlisted in `.gitleaks.toml`.

## Exceptions policy

No silent suppression. Every exception carries a reason, a ticket and a review date:

- **Bandit:** inline `# nosec Bxxx` plus a comment with reason and `review YYYY-MM-DD (AT-250)`. Current entries (review 2027-04-15): B106 in `core/shared/utils/cleanup.py` (token kind, not a credential), B311 in `tombola/draw/domain/draw_algorithm.py` (seeded `Random` is test-only, production uses `SystemRandom`), B405 in `membership/donator/domain/logo_validation.py` (exception type only; parsing uses `defusedxml`).
- **gitleaks:** `[[allowlists]]` entries in `.gitleaks.toml` with `description` and review date. Prefer narrow `paths` + `targetRules`. A real leaked secret must be rotated first; only then add a fingerprint ignore.
- **pip-audit / npm audit:** `--ignore-vuln` only with an inline `expires YYYY-MM-DD, Ticket #<n>` comment (for a private ticket `Refs mueller-schoebel/akt-audits#<n>`). Current entries, both set in `tests.yml` and `security-scans.yml`: (1) (expires 2027-01-31, #1162 im alten Repo): `CVE-2026-137940` (Pillow 13.0.0, no fixed version yet). The crash needs an `ImageMath` divide or modulo; the backend never uses `ImageMath`, and Pillow's own GIF writer uses it without either operation. (2) (expires 2027-01-31, Refs mueller-schoebel/akt-audits#127): `GHSA-g75f-g53v-794x` (bleach 6.4.0, no fixed version). Only `linkify(parse_email=True)` is affected; the backend calls only `bleach.clean()` (`core/shared/utils/sanitization.py`).

## Decisions (Vorschlag - von Max zu bestaetigen)

1. **Bandit threshold `-l` (low+).** Costs nothing today (0 findings). Alternative: keep `-ll`.
2. **npm audit incl. dev: scheduled, critical, not on PRs.** Reason: 3 criticals + 26 highs exist in tooling and cannot be fixed without `npm audit fix --force` style changes. Proposal: clean up (Dependabot / `npm audit fix`), then move the dev audit into `tests.yml` `security-checks` at `--audit-level=critical` (later `high`).
3. **gitleaks as own workflow**, not wired into `ci-status` (that job can only depend on jobs of `tests.yml`). To make it merge-blocking, add `Secret Scan (gitleaks)` as required status check in branch protection (repo setting, not done here).
4. **GitHub secret scanning + push protection:** additionally enable in Settings > Code security (availability for private personal repos depends on plan). Not changed by this PR.

## CodeQL availability

The repository is private and code scanning is not enabled (API answers 403 "Code scanning is not enabled"). CodeQL on private repos needs GitHub Advanced Security (organisation/Enterprise). `codeql.yml` is therefore gated: the job runs only if the repo is public or the repository variable `CODEQL_ENABLED` is `true`; otherwise it is skipped (no red check). Once GHAS is available: set `CODEQL_ENABLED=true`, optionally require the `CodeQL (python)` and `CodeQL (javascript-typescript)` checks.

## Pinning

New workflows pin actions to full commit SHAs with a version comment. gitleaks runs from a container image pinned by digest (v8.30.1). Existing workflows still use tag pins (out of scope).
