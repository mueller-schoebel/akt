# Branch rulesets (AT-241)

The branch protection of `dev` and `main` is versioned in the repo as GitHub rulesets:

- [`.github/rulesets/dev.json`](../../../../../../.github/rulesets/dev.json) (`protect-dev`, live id `30709837`)
- [`.github/rulesets/main.json`](../../../../../../.github/rulesets/main.json) (`protect-main`, live id `30709835`)

These files are the source of truth. The files also contain the defaults GitHub adds on create (e.g. `allowed_merge_methods`,
`do_not_enforce_on_create`), so file and live should be equal; `main.json` currently is not (see
[Releases and `main`](#releases-and-main)). GitHub does **not** apply them automatically; a maintainer
applies them by hand (see below), and `check_rulesets.py diff` reports drift.

## Rules

| Rule                                 | `dev` | `main` | Why                                                            |
| ------------------------------------ | ----- | ------ | -------------------------------------------------------------- |
| `deletion` (no branch deletion)      | yes   | yes    | Long-lived branches must not disappear.                        |
| `non_fast_forward` (no force-push)   | yes   | yes    | History is never rewritten.                                    |
| `pull_request` (0 approvals)         | yes   | no     | Every change reaches `dev` via a PR, so the PR checks run.     |
| `required_status_checks`             | yes   | no     | `CI Status Check`, `PR Fast Check`, `Secret Scan (gitleaks)`.  |
| Bypass actors                        | none  | none   | Nobody, including admins, skips the rules.                     |

The required checks are job `name:` values in `.github/workflows/*.yml`. `check_rulesets.py validate`
(runs in [PR dev checks](../pr-checks/pr-dev-checks.md)) fails when a context no longer exists, so
renaming a job cannot silently break the ruleset.

## Releases and `main`

A release does not write to `main`: semantic-release only creates the `vX.Y.Z` tag and the GitHub release
(#102, [Workflow orchestration](../workflow-orchestration.md)). The branch rulesets do not cover tags, so
`main` needs no bypass actor and can require a PR and status checks like `dev`.

The live `protect-main` ruleset already requires both (`CI Status Check`, `Secret Scan (gitleaks)`), but
`main.json` and the table above do not contain these rules yet. Do not apply `main.json` before it is
updated: that would remove them from the live ruleset. `check_rulesets.py diff` shows the difference.

In addition, the `verify-tested` release gate (AT-242) and the
[`Dev Deploy Gate`](../deploy-gate/dev-deploy-gate.md) check apply.

## Apply (maintainer only)

Create a ruleset:

```bash
gh api -X POST repos/mueller-schoebel/akt/rulesets --input .github/rulesets/dev.json
gh api -X POST repos/mueller-schoebel/akt/rulesets --input .github/rulesets/main.json
```

Update an existing ruleset (id from `gh api repos/mueller-schoebel/akt/rulesets`):

```bash
gh api -X PUT repos/mueller-schoebel/akt/rulesets/<dev-ruleset-id> --input .github/rulesets/dev.json
gh api -X PUT repos/mueller-schoebel/akt/rulesets/<main-ruleset-id> --input .github/rulesets/main.json
```

## Check drift

```bash
python3 scripts/ci/check_rulesets.py diff
```

Read-only: fetches the live rulesets, compares rules, conditions and bypass actors with the files and
exits 1 on any difference.

## Before making the repository public

See AT-346.
