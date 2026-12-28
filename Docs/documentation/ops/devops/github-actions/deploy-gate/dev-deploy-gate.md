# Manual Test Deploy and Main Deploy Gate

> **Hinweis (Repo `mueller-schoebel/akt`):** Das Deploy wird im privaten Betriebsrepo ausgeführt (Übergangslösung `deploy-from-public`); dieses Repo enthält keinen Deploy-Workflow (nur `.github/deploy.yml.template`) und keinen Self-hosted-Runner. Beschriebene Deploy-Schritte laufen dort.

The `test` environment is deployed **manually**. A pull request into `main` only passes the
`Dev Deploy Gate` check if its head commit was deployed successfully to `test` before.

## Manual test deploy

`deploy.yml` no longer runs on pushes to `dev` (no 5-minute redeploys, no `TEST_DEPLOY_ENABLED`
repository variable). Triggers are:

| Trigger                                | Target                           |
| -------------------------------------- | -------------------------------- |
| `workflow_run` (Release on `main`)     | `production` (unchanged)         |
| `workflow_dispatch`, `environment=test` | `test` (default of the dispatch) |

Start a test deploy via **Actions → Deploy → Run workflow** (branch `dev`, `environment=test`) or:

```bash
gh workflow run deploy.yml -f environment=test --ref dev
```

Runs are serialized per target (`concurrency` group `deploy-<target>`). Every run creates a GitHub
Deployment for the environment `test`, which the gate reads.

## The gate: `Dev Deploy Gate`

`.github/workflows/main-deploy-gate.yml` runs on pull requests targeting `main` (opened,
synchronize, reopened, ready_for_review) and on `workflow_dispatch`. The job `Dev Deploy Gate`
fails unless a GitHub Deployment to environment `test` exists for the PR head SHA whose latest
status is `success`.

- A new commit on `dev` changes the head SHA, so the PR needs a new test deploy and a re-run of the gate
  (Actions → Main Deploy Gate → re-run, or push triggers it again, but it stays red until deployed).
- The gate is deliberately strict: PRs into `main` from any branch other than `dev` of this repository fail.
- Exception procedure (for example a hotfix branch): deploy that commit to test via
  `workflow_dispatch` with the `ref` input of `deploy.yml` (available once PR #569 is merged), then re-run the gate.
  The gate itself checks the SHA, not the branch, for manual `workflow_dispatch` runs.

## Merge flow

1. Feature PR into `dev`, CI green, merge.
2. On `dev`: run the manual test deploy (above) and wait for it to finish.
3. Verify the change on the test environment.
4. Open the `dev` → `main` PR. `Dev Deploy Gate` passes for the deployed head SHA.
5. A human merges. The Release workflow then deploys to production.

## AT-241: make the gate required (human decision)

This repository does not configure branch protection or rulesets itself. Under AT-241, add the
status check `Dev Deploy Gate` as a **required check** for `main`. Until then the gate is advisory.
