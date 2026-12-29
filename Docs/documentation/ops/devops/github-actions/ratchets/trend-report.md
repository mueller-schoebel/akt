# Weekly trend report (AT-304)

Workflow: `.github/workflows/trend-report.yml` (job `Weekly Trend Report`). Script: `scripts/ci/trend_report.py` (stdlib only, tests in `scripts/ci/trend_report_test.py`).

## What it does

Every Monday at 06:43 UTC (after the `security-scans.yml` schedule) and on manual dispatch it collects metrics that other jobs already produce and writes `trend-report.json` + `trend-report.md` as artifact `trend-report` (kept 90 days) and as job summary. Each metric shows the value, last week's value, the delta, a better/worse trend and the ratchet baseline if there is one.

It is **report only**: a worse value never turns it red. Gating stays with the [ratchets](ratchets.md) and the scanners.

## Inputs

| Metric | Input | Produced by |
| --- | --- | --- |
| ratchet values (`migration_known_drift`, `make_direct_allowlist`, `trivy_ignored_vulnerabilities`) | repo files | measured in the job |
| `frontend_eslint_warnings` | `npm run lint:eslint-json` | measured in the job |
| `backend_coverage` | artifact `backend-coverage-xml` | `tests.yml` backend job (full suite) |
| `frontend_coverage` (lines) | artifact `frontend-coverage-summary` | `tests.yml` frontend job (full suite) |
| `a11y_violations`, `a11y_minor_moderate` | artifact `a11y-report` | `tests.yml` E2E job (full suite) |
| `npm_audit_dev_<severity>` | artifact `npm-audit-dev-report` | `security-scans.yml` schedule |
| `pip_audit_vulnerabilities` | artifact `pip-audit-scheduled-report`, else `pip-audit-report` | `security-scans.yml` schedule, else `tests.yml` |
| `bandit_findings`, `bandit_high` | artifact `bandit-scheduled-report` (`BANDIT_REPORT=... make lint-bandit`) | `security-scans.yml` schedule (AT-351) |
| `trivy_vulnerabilities` (HIGH/CRITICAL, fixable, after `.trivyignore.yaml`, summed over images) | artifacts `trivy-report-<service>` | `docker-checks.yml` (PR to main, `security-scans.yml` schedule; AT-351) |
| `ci_seconds: <job name>` (median job duration in seconds) | jobs API | last 5 successful `tests.yml` dispatch runs on `dev` (nightly or manual) |
| deltas | artifact `trend-report` | last week's run |

For each name the job takes the newest non-expired artifact in the repository (any branch); the summary lists which run it came from. A missing input is shown as "not available this week", never as 0. The full suite only runs on PRs into `main` and dependabot PRs, so coverage and a11y values can be up to 30 days old (artifact retention).

## Security

Top-level `permissions: contents: read`; the job adds `actions: read` to download artifacts and read job times. No secrets, no external services, checkout without persisted credentials. Artifacts are parsed as JSON/XML data only, never executed. Actions are SHA-pinned (`check_workflow_hardening.py`).

## Running it

Schedules start only from the default branch, so the first scheduled run happens after the next `dev` -> `main` release. Manually: `gh workflow run trend-report.yml --ref main`. Locally, with any subset of inputs:

```bash
python3 scripts/ci/trend_report.py report --eslint-json App/Frontend/eslint-report.json \
  --a11y-report App/Frontend/a11y-report --out-json /tmp/trend.json --out-md /tmp/trend.md
python3 scripts/ci/trend_report.py a11y App/Frontend/a11y-report   # table of axe findings
```

The Trivy metric's source names how many image reports were found; fewer than 3 means an image was not scanned that week, not that it got cleaner. Semgrep tenant findings are gated per PR by the ratchet `semgrep_tenant_findings` and are not part of the weekly report.
