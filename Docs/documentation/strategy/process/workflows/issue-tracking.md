# Issue Tracking with GitHub Projects

Work items live as GitHub Issues in the repository of their project, and on the board of their
area. Product work for this repository (`mueller-schoebel/akt`) lives on the org board
[AdventskalenderTombola Roadmap](https://github.com/orgs/mueller-schoebel/projects/1)
(`mueller-schoebel`, project 1).
Jira project AT is archived (read-only); old keys stay as a reference in the field Jira-Key.

**Security and audit tickets** (findings, audit reports, anything that must not be public before a
fix exists) live in the private repository `mueller-schoebel/akt-audits`. In public places (PRs,
commits, issues here) refer to them only as `Refs mueller-schoebel/akt-audits#<n>`, without
details.

## Project fields

| Field | Values | Meaning |
|---|---|---|
| Status | Todo, In Progress, On dev, Done | See [Status flow](#status-flow) |
| Priority | P0 critical, P1 high, P2 normal, P3 low | Jira Highest = P0, High = P1, Medium = P2, Low/Lowest = P3 |
| Projekt | AT, Rödelheim, SVF, VD, GbR | Which project the item belongs to; the board views filter on it |
| Worked by | human, agent | Who does the work; `human-only` issues are always `human` |
| Jira-Key | text, e.g. `AT-123` | Old key of a migrated ticket; keeps references traceable |
| Milestone | repository milestones | Release grouping |
| Parent issue | built-in | Epics are parent issues, stories and tasks are sub-issues |

## Status flow

The `project-status` workflow (AT-276) and `make claim` set the Status field; nobody sets it by
hand, except to correct drift. A pull request names its issues in the body with `Refs #n` (or `Closes`, `Fixes`,
`Resolves`; lists like `Refs #1, #2` work). References inside fenced code blocks, `>` quotes,
inline code or HTML comments do not count, nor does a keyword directly after a negation
("does not fix", "won't close").

| Event | Status | Set by |
|---|---|---|
| Issue created from a template | Todo | template |
| Issue claimed (also sets Worked by) | In Progress | `make claim` ([tooling](#tooling)) |
| PR into `dev` opened, reopened, or switched between draft and ready (from Todo only) | In Progress | `pr-status` job |
| PR into `dev` merged (never moves Done back; a body edit after the merge moves nothing) | On dev | `pr-status` job |
| PR into `dev` closed without merge (from In Progress only, unless another open PR still names the issue) | Todo | `pr-status` job |
| Release: `v*` tag on `main` after a successful `Release (semantic)` run; issues of the PRs into `dev` in that release that are On dev | closed as completed, comment "Released in <version> (main <sha>).", then Done | `release-status` job |

Which PRs belong to a release comes from GitHub merge commits only: the first-parent merges on
`main` since the previous `v*` tag are the release PRs, and for each of them the first-parent
merges of `dev` it brings in are the PRs into `dev`. Commit subjects on feature branches (for
example `title (#n)`) never count. Only PRs into `dev` supply issues; references in the release
PR body do not. A PR whose body was edited after its merge supplies nothing and is listed as a
warning in the job summary; so is a PR number that GitHub does not know. The first release
without a previous `v*` tag uses the full history.

The summary also warns about an issue that a merged PR of the release names but that is still
Todo or In Progress, and about a range without release PR merge commits (squash or rebase
merge). Neither changes a status: check those issues by hand. Each release has its own run
queue, so a waiting run is not replaced by the run of another release.

The author of the release PR (base `main`, head `dev`) may add a line `Keep-open: #n, #m` to its
body; those issues stay as they are. They remain On dev, also after later releases, until
someone sets them by hand or a later release has a new PR into `dev` that names them.
`Keep-open` lines in any other PR are ignored. Write
`Refs #n` in the release body, not `Closes #n`: GitHub closes issues named by closing keywords
when a PR merges into `main`, which skips the `Keep-open` line.

`workflow_dispatch` on `project-status` runs the release step by hand, only from `main` or `dev`.
With `dry_run` (default `true`) it prints the planned changes to the job summary and writes
nothing. The optional `tag` input picks the release (default: newest `v*` tag) and must look like
`vX.Y.Z`. The tagged commit must be on `main`.

**Security.** `PROJECT_TOKEN` is a classic PAT (see below). It acts with the full rights of its
account: every repository and every project the token owner can reach. That is broad, so the environment restriction
below is the main containment. Since
2025-12-08 GitHub takes the workflow file and `GITHUB_REF` of `pull_request_target` and
`workflow_run` runs from the default branch (`main`)
([changelog](https://github.blog/changelog/2025-11-07-actions-pull_request_target-and-environment-branch-protections-changes/)),
so changes to `project-status.yml` take effect only once they reach `main`. The PR job checks out
the script from `dev`, reads only the event JSON and `gh`, and never checks out code from the PR.
Fork PRs and Dependabot PRs are skipped. `release-status` runs only for `main` (`workflow_run`)
or from `main`/`dev` (manual). These conditions live in the workflow file, so on their own they
do not stop a person who can push a branch from dispatching a changed copy of the workflow, or
from adding another workflow that reads a repository secret. The environment below closes that
gap.

### Environment `project-status` and board variables

Every job that uses `PROJECT_TOKEN` (`project-status`, `audit-tickets`, `token-expiry`) runs in the
environment `project-status`:

- Target setup: the environment holds the secret `PROJECT_TOKEN` and allows only the branches
  `main` and `dev`. Deployment branch rules are matched against `GITHUB_REF`; for
  `pull_request_target`, `workflow_run` and `schedule` that is `main`, for the `audit-tickets`
  push it is `dev`, for a manual run it is the selected branch. A run from any other branch does
  not get the token.
- Before that setup, nothing changes: GitHub creates a missing environment on the first run,
  without protection rules or secrets, and the job keeps reading the repository secret
  `PROJECT_TOKEN` (per GitHub docs: repository secrets are read when the run is queued; not yet
  observed in this repository). Once an environment secret of the same name exists, it takes
  precedence over the repository secret (lowest level wins, per GitHub docs).
- Each run of an environment job also shows up as a deployment to `project-status` (on the PR
  timeline for the PR job). That is cosmetic.

The board itself is set by two repository variables (Settings, Secrets and variables, Actions,
Variables):

| Variable | Value | Unset |
|---|---|---|
| `BOARD_OWNER` | `mueller-schoebel` | `mueller-schoebel` |
| `BOARD_NUMBER` | `1` | `1`; the workflow jobs are skipped while the variable is unset |

**Switch.** `project-status.yml` runs only while the repository variable `BOARD_NUMBER` is set.
Without it, and without the secret `PROJECT_TOKEN`, the jobs are skipped (a `secrets` check is not
possible in a job `if`, so the variable is the switch). To enable the board automation, create the
secret `PROJECT_TOKEN` (environment `project-status`) and set `BOARD_NUMBER=1`.

`scripts/ci/project_status.py` and `scripts/audit/publish_tickets.py` (via `AUDIT_OWNER`/
`AUDIT_PROJECT` in `audit-tickets.yml`) read them. The owner must match `[A-Za-z0-9-]+`, the
number must be digits only; otherwise `project_status.py` stops before any GitHub call.

**Token.** `PROJECT_TOKEN` needs write access to the org board (field `project`) and issue access
in this repository (and, for `audit-tickets`, issue writes). A classic PAT with the scopes `project`
and `repo` is the simple choice; a fine-grained token owned by the organisation works for an org
board as well. Note its expiry date: `token-expiry` reads the register `.github/token-register.yml` and opens a
reminder issue 14 days ahead. Renewal steps: [token renewal](../../../ops/release/token-renewal/README.md).

**Known gaps.** A PR body can still be edited after the merge; the release side detects this only
through the PR's last edit time and then skips the PR. When a `closed` run of a merged PR is
replaced in the queue by a later `edited` run, its issues stay In Progress and the release does
not close them (fails safe; fix by hand). Lists that reach the `gh` limits (1000 board items, 300
open PRs into `dev`) abort the run with an error instead of being cut off.

Board items whose content the project token cannot read (no repository access to the issue) are
skipped and counted in the job summary; the workflow changes nothing for them. A classic PAT with
the `repo` scope reads this repository's issues, so a non-zero count points to a token problem.

## Tooling

Run these in a checkout of this repository with your own `gh` login (scopes `repo` and `project`).
Code and tests: `scripts/workflow/`.

| Command | What it does | Writes |
|---|---|---|
| `make claim ISSUE=<n>` | Claim before working: branch `<type>/issue-<n>-<slug>` with one empty commit on `dev`, assignee, Status In Progress, Worked by, draft PR into `dev` with `Refs #<n>` | yes |
| `make board` | Open items of this repository per status, with priority, assignee, Worked by and PR; flags `STALE` (PR without update for `CLAIM_STALE_HOURS`, default 48), `DOUBLE`, `NO-PR` | no |
| `make status-check` | Compares the board with issues and PRs; fails on drift | no |
| `make pr [PR=<n>]` | Marks the draft PR of the current branch into `dev` ready, then pushes | yes |

**Claim.** It refuses, and writes nothing, when the issue is closed or `human-only`, assigned to
somebody else, named by an open PR into `dev`, already has an `issue-<n>` branch, is On dev or Done
on the board, or is In Progress without your assignment. The open PR and branch checks also apply to
your own login, because parallel agents share it. Options: `DRY_RUN=1` (check and print the plan),
`WORKED_BY=human` (default `agent`), `FOLLOW_UP=1` (further work on an On dev or Done issue). If a
step fails, the earlier steps are undone; what cannot be undone is printed. The push runs the
pre-push hook, so it takes a while and needs a set-up checkout. Priority messages are hints and
never block.

**Status check.** Drift: an open issue that is not on the board or has no status; Todo with an open
PR; Todo or In Progress with a merged PR into `dev` and no open one; open but Done; closed but not
Done (closed as not planned or duplicate is fine). Missing priority and In Progress without a PR are hints only.

**Ready for review.** `make pr` refuses on `main`, `dev`, uncommitted changes, a branch without file
changes, a PR that is not into `dev` or names no issue, a Handoff section still holding the claim
text, and a title that fails commitlint. It marks the PR ready before the push, so that no run for a
draft can block it, and turns it back into a draft if the push fails (for example in the pre-push hook).
Until the push is through, the PR is ready with its old commits: do not merge it in that time.

## Labels

| Label | Use |
|---|---|
| `story` | User-facing requirement |
| `task` | Small, bounded piece of work |
| `enabler` | Technical or organisational prerequisite |
| `bug` | Behaviour differs from what is expected |
| `epic` | Parent issue that groups sub-issues |
| `human-only` | Needs a person: account settings, costs, legal decisions. Agents do not pick these up |

Domain labels (`security`, `privacy`, `pwa`, `audit-*`) are added as needed.

`human-only` is the only marker for human work. Titles carry no `[Mensch]` prefix.

## Issue templates

`.github/ISSUE_TEMPLATE/` holds `story.yml` (stories, tasks, enablers) and `bug.yml`.
Blank issues are disabled. Both templates add the issue to the project, where it starts as
`Todo`. Templates only take effect once they are on the default branch (`main`).

## Projekt-Strategie

- **Software projects** (with a repository, e.g. `mueller-schoebel/akt`): issues live in the
  project's repository. The board shows them via the `Projekt` field.
- **Non-software projects and GbR-internal work** (e.g. Rödelheim, GbR admin): issues live in
  a private repository of the organisation, tagged with `Projekt`.
- **One board per area, never mixed.** AT issues go on the AT board, GbR issues on the GbR board.
  Views filter by `Projekt` within a board. Draft items without a repository are not used: they
  have no history and no link to commits or PRs.
- Product issues are created in `mueller-schoebel/akt`; security and audit tickets in the private
  `mueller-schoebel/akt-audits`.
