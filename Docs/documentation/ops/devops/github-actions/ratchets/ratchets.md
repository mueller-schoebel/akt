# Ratchets: baselines that may only improve

Introduced with AT-314 (epic AT-311). Script: `scripts/ci/ratchet.py` (stdlib only, tests in `scripts/ci/ratchet_test.py`). Baseline: `.ratchets/baseline.json`.

## Rule

A measured value that gets **worse** than its baseline fails the check. A value that gets **better** passes and prints a hint to lock it in. The baseline is a one-way valve: it moves only toward better.

## Metrics

| Metric                          | Direction | Measured from                                    | Runs in                                      |
| ------------------------------- | --------- | ------------------------------------------------ | -------------------------------------------- |
| `backend_coverage`              | higher    | `App/Backend/coverage.xml` (line rate, percent)  | `tests.yml` backend job (full suite)         |
| `frontend_coverage`, `frontend_coverage_statements` / `_functions` / `_branches` | higher | `App/Frontend/coverage/coverage-summary.json` (total lines / statements / functions / branches, percent) | `tests.yml` frontend job (full suite) |
| `frontend_eslint_warnings`      | lower     | `npm run lint:eslint-json` report (warningCount) | `PR Checks (dev)` frontend job               |
| `frontend_dead_code`            | lower     | unused files, exports, types and members in `npm run lint:dead-code-json`, without barrels and `src/tests/` | `PR Checks (dev)` frontend job |
| `migration_known_drift`         | lower     | entries of `KNOWN_DRIFT` (`check_migration_db.py`) | `PR Checks (dev)` backend job, `pre-push`  |
| `make_direct_allowlist`         | lower     | entries of `DIRECT_ALLOWLIST` (`check_make_target_drift.py`) | same                       |
| `trivy_ignored_vulnerabilities` | lower     | `- id:` entries in `.trivyignore.yaml`           | same                                         |
| `a11y_violations`               | lower     | serious/critical axe rule violations per screen/theme in `App/Frontend/a11y-report/` | `tests.yml` E2E job (AT-304) |
| `semgrep_tenant_findings`       | lower     | results of the `tenant-*` rules in `semgrep --json` (`make lint-semgrep`) | `PR Checks (dev)` backend job (AT-351) |
| `skill_findings`                | lower     | entries of `BASELINE` (`check_skills.py`)        | `PR Checks (dev)` backend job, `pre-push` (#43) |

Current values live only in the baseline file. Coverage has a `tolerance` of 0.2 percentage points so xdist or timing noise does not fail a PR; `--cov-fail-under` in `tests.yml` stays as the hard floor. Metrics whose input is external (coverage, eslint, dead code, a11y, semgrep) are skipped when the matching `--fallow-json` / `--coverage-xml` / `--coverage-summary` / `--eslint-json` / `--a11y-report` / `--semgrep-json` flag is absent, so `python3 scripts/ci/ratchet.py check` (pre-push, under 1 s) only checks the self-measuring ones.

## a11y violations (AT-304)

The a11y smoke ([`a11y.spec.ts`](../../../../../../App/Frontend/src/App/e2e/a11y.spec.ts)) does not fail on violations itself. `a11y_violations` counts one per (screen, theme, axe rule) with impact `serious` or `critical`, so a rule hitting 100 table cells counts once and seeded data does not make the number jitter. Minor/moderate findings only appear in the E2E job summary and the trend report. The source's `reports` field (24 = 12 scans x 2 themes: the org and super admin screens, login, the users tab, the prize form showing its errors, and at phone width the drawer, home and users) turns a missing report into an error (exit 2) instead of a fake improvement; adding a screen means editing `reports` and the baseline in the same PR.

Baseline 2026-10-23 (12): `label` (critical) on every org screen for one header input and on most inputs of the draw screen, plus `aria-hidden-focus` (serious) on the customers table's antd measure row; login and Super Admin are clean. Fixing them lowers the count; lock it in with `--update`.

## Semgrep tenant findings (AT-351)

`semgrep-json` counts results whose rule id starts with `rule_prefix` (`tenant-`). Semgrep scan errors or a scan of zero files are an error (exit 2), not an improvement. Baseline 2026-10-28: 0 (all four rules, `App/Backend/app` without tests). Rules and allowlist: [security scanning](../../../security/security-practices/security-scanning.md#semgrep-tenant-isolation-rules-at-351).

## Skill findings (#43)

`scripts/ci/check_skills.py` checks every agent skill: `SKILL.md` with frontmatter, `name` equal to the folder, `description` starting with `Use when`, no reference to a missing file, and a `## Check` section that runs an existing make target (a skill without one counts as unfinished). Path references are Markdown links and code spans starting with a repo-root folder such as `App/` or `Docs/`; `app/...` or `src/...` shorthand is not checked. Scope: `.agents/skills`, `SKILL.md` files below `.github/agents/skills` (none yet) and the Claude-only skills in `.claude/skills`.

Open findings are named entries in `BASELINE` in the script, so a new finding cannot hide behind a fixed one. A new finding and a stale entry both fail. After fixing a skill, remove its entries and run `python3 scripts/ci/ratchet.py check --update`.

## DB index gaps (AT-318)

`App/Backend/scripts/check_db_indexes.py` (step `DB index gate` in `migration-checks.yml`) reads the migrated schemas, `public` (branch `default`) and every org schema (`org_<uuid>`, branch `org`), not the migration files: the migrations are Python (batch operations, raw SQL), and the reflected catalog shows an index however it was created (`op.create_index`, `index=True`). Every foreign key and every scope column (`organization_id`, `org_id`, `year_id`, `year`) needs a covering key: a plain index, primary key or unique constraint whose leading column(s) are the foreign key's columns (any order), or whose first column is the scope column. Partial indexes and expression indexes do not cover.

Known gaps are a set in `.ratchets/db-index-baseline.json` (`{"default": {"<table>": ["fk(col)", "year"]}, "org": {...}}`). It is not a `ratchet.py` metric on purpose: a count would let a new gap hide behind a fixed one, and a count cannot name a stale entry. The gate fails on a new gap, on a stale entry (covered again, remove it), and on an entry that the PR's base branch does not have (`origin/main` for a release PR, `origin/dev` for a PR into dev; the baseline only shrinks).

Where it runs: `migration-checks` in `tests.yml` runs for PRs into `main` (the dev-to-main release PR), manual dispatch and Dependabot PRs that only change `requirements*.txt`, not for regular feature PRs into `dev` (scope in `scripts/ci/ci_scope.py`). A gap added on dev is therefore caught at the release PR, where the comparison is against `main`.

- **Gap fixed**: `make -C App/Backend db-index-baseline` against a database at head with an org schema (`DATABASE_URL`, see the `Migrate empty database` step), then commit the shrunk file.
- **New gap**: add an index in a migration. A baseline entry is not an option.
- Baseline 2026-12-08: 14 entries (default 8, org 6), e.g. `token_blacklist: fk(user_id)`, `items: year` (no index besides the primary key), `winning_number: year` (only the unique `(number, year)` exists).

## Lint and type suppressions (#26)

`scripts/ci/check_suppressions.py` (tests in `check_suppressions_test.py`) runs in `PR Checks (dev)` (backend job, so it is part of the required `PR Fast Check`) and in `pre-push`. `.ratchets/suppressions-baseline.json` lists, per file, how often each `<directive>:<rule>` occurs. It covers all Python, TypeScript and JavaScript files of the repository, including the PP team's paths: `noqa` (also file-wide `ruff:`/`flake8:`), `ruff: disable|ignore|file-ignore[...]`, `type: ignore`, `pyright:`, `mypy:`, `pylint: disable`, `nosec`, `nosem`/`nosemgrep`, `eslint-disable*`, inline `/* eslint rule: off */`, `@ts-ignore` / `@ts-expect-error` / `@ts-nocheck` and `fallow-ignore-*`. A directive without a rule has the key `*`. It is not a `ratchet.py` total, because a total would let a new suppression hide behind a removed one.

- **New suppression** (higher count): fix the finding. If it is really needed, raise the count in the baseline by hand, say why next to the directive and in the PR; the reviewer approves that diff.
- **Removed suppression** (lower count): `python3 scripts/ci/check_suppressions.py --update`. It only lowers counts.
- **Moved or renamed file**: move its entry in the baseline.

Limits: the gate makes every new suppression visible in the baseline diff, it does not enforce a human approval. The script and baseline come from the PR's own checkout, and branch protection requires no approving review. Rule exclusions in tool configs (`per-file-ignores`, ESLint config) are not scanned. A swap of one suppression for another with the same file, directive and rule is not detected.

## Update procedure

- **Better** (coverage up, list shrunk): run `python3 scripts/ci/ratchet.py check --update [--coverage-xml ...] [--coverage-summary ...] [--eslint-json ...]`. It writes only improvements and never a worsening, then commit the baseline file.
- **Worse**: fix the regression. If it is deliberate (for example a new allowlist entry), edit `.ratchets/baseline.json` by hand in the same PR and state the reason in the PR description; a reviewer must agree. Adding a Trivy ignore or allowlist entry therefore always shows up as a reviewed baseline diff.
- **Malformed baseline** (bad JSON, missing field, unknown source): exit code 2 with a message naming the metric.

## Adding a metric

Add an entry with `value`, `direction`, optional `tolerance` and a `source` of kind `ast-len`, `regex-count`, `coverage-xml`, `coverage-summary` (with `metric`), `eslint-json`, `fallow-json`, `a11y-report` or `semgrep-json`, then run the check. Keep sources deterministic and cheap; anything needing new tooling belongs in a follow-up.
