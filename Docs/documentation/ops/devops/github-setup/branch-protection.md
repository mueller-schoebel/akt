# Branch Protection Rules

> **TL;DR:** Main branch requires 1 approval + all CI checks + linear history (production). Dev branch requires CI checks only (faster merges). Enable Dependabot auto-merge in Actions settings. Add CODEOWNERS for auto-reviewer assignment.

Configure GitHub branch protections to enforce code quality and prevent accidental breaks to production.

## Main Branch (Production)

### Required Checks

```text
✅ Quick Checks
✅ Frontend Tests & Lint
✅ Backend Tests & Lint
✅ Security Audit
✅ CI Status Check
```

### Settings

```yaml
Status checks must pass: ✅
Branches up to date: ✅
Require approvals: 1
Dismiss stale reviews: ✅
Linear history: ✅ (clean commits)
Allow force pushes: ❌
Allow deletions: ❌
```

## Dev Branch (Development)

### Required Checks

```yaml
✅ CI Status Check
```

### Settings

```yaml
Status checks must pass: ✅
Branches up to date: ⬜ (optional)
Require approvals: 0-1 (flexible)
Linear history: ⬜ (optional)
Allow force pushes: ⬜ (for rebasing)
Allow deletions: ❌
```

## Setup via GitHub UI

1. **Settings** → **Branches** → **Add rule**
2. Branch name: `main` (repeat for `dev`)
3. Configure checkboxes above
4. **Create** to save

## Setup via CLI

```bash
# Main branch protection
gh api repos/MaxNize/AdventskalenderTombola/branches/main/protection \
  --method PUT \
  --field required_status_checks='{"strict":true,"contexts":["Quick Checks","Frontend Tests & Lint","Backend Tests & Lint","Security Audit"]}' \
  --field enforce_admins=true \
  --field required_pull_request_reviews='{"dismiss_stale_reviews":true,"required_approving_review_count":1}' \
  --field required_linear_history=true \
  --field allow_force_pushes=false \
  --field allow_deletions=false

# Dev branch (looser)
gh api repos/MaxNize/AdventskalenderTombola/branches/dev/protection \
  --method PUT \
  --field required_status_checks='{"strict":false,"contexts":["CI Status Check"]}' \
  --field enforce_admins=false \
  --field allow_force_pushes=true \
  --field allow_deletions=false
```

## Dependabot Auto-Merge

**Settings** → **Actions** → **General**:

1. Workflow permissions: **Read and write**
2. ✅ **Allow GitHub Actions to create and approve pull requests**

## Code Owners (Optional)

Create `.github/CODEOWNERS`:

```bash
/App/Backend/ @MaxNize
/App/Frontend/ @MaxNize
/.github/ @MaxNize
/Docs/ @MaxNize
```

Auto-assigns reviewers based on modified files.

## Related Documentation

- — Self-hosted runners
- [Testing in CI/CD](../testing-ci-cd.md) — Workflow configuration
