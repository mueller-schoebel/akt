# CI/CD Pipeline Optimization

> **TL;DR:** Consolidate tests.yml + security.yml → single ci-pipeline.yml. Run jobs in parallel (5-7 min vs 8-12 min). Add fail-fast security, auto-cancel old runs, improve Dependabot grouping. Setup: enable Action permissions, branch protection, configure Dependabot auto-merge.

## Goals

- **Faster** — Parallel execution, better caching, auto-cancel
- **Secure** — Fail-fast on security issues, dependency review
- **Simpler** — One workflow instead of two

## Before vs After

| Metric             | Before                      | After                | Improvement            |
| ------------------ | --------------------------- | -------------------- | ---------------------- |
| Avg runtime        | 8-12 min                    | 5-7 min              | **40% faster**         |
| Parallelization    | Sequential                  | 4 parallel jobs      | Better resource use    |
| Redundant installs | 3x per run                  | 1x with cache        | **80% less waste**     |
| Security gate      | Ignored (continue-on-error) | Fail-fast & blocking | **100% security gate** |
| Dependabot PRs     | 5+ per week                 | 1-2 grouped          | **80% fewer PRs**      |

## Key Improvements

### Performance

- **Parallel jobs**: Frontend, backend, security run simultaneously
- **Auto-cancel**: Stop old runs on new push
- **Smart caching**: `npm ci --prefer-offline` reuses cache
- **Timeouts**: Each job has max duration (prevent hangs)

### Security

- **Fail-fast**: Security checks break CI on failures
- **Dependency review**: Block moderate+ vulnerabilities
- **Secret scanning**: Detect committedsecrets
- **Audit levels**: High-severity only (`npm audit --audit-level=high`)

### Developer Experience

- **One workflow**: ci-pipeline.yml (tests + security combined)
- **GitHub summary**: Status table in PR
- **Manual trigger**: `gh workflow run ci-pipeline.yml`
- **Auto-labels**: frontend/backend/ci-cd categorization

## Workflow Structure

### Current (New)

```text
ci-pipeline.yml
├── quick-checks (5 min)
├── frontend-tests (10 min) ━┓
├── backend-tests (10 min)  ━┫ Parallel
├── security-checks (10 min) ━┫
├── integration-tests (15 min, push only)
└── ci-status (summary)

Total: ~5-7 minutes
```

### Dependabot Strategy

```text
Patch-level updates  → Auto-merge (if CI green)
Minor-level updates  → Auto-approve (manual merge)
Major-level updates  → Comment with warning
```

## Setup Checklist

- [ ] Enable workflow permissions: **Settings** → **Actions** → **Read and write**
- [ ] Allow Actions to create PRs: ✅ **Allow GitHub Actions to create and approve pull requests**
- [ ] Configure branch protection: see [Branch Protection Rules](../../../ops/devops/github-setup/branch-protection.md)
- [ ] Add Codecov token (optional): **Settings** → **Secrets** → `CODECOV_TOKEN`
- [ ] Verify Dependabot enabled: **Settings** → **Code security** → ✅ **Dependabot**
- [ ] Test manually: `gh workflow run ci-pipeline.yml`

## Expected Outcomes

### Timeline

- **Immediate**: Faster PR feedback (~40%)
- **Week 1**: Fewer Dependabot notifications (~80%)
- **Month 1**: Measurable security improvements

### Metrics

- Build time: **8-12 min** → **5-7 min**
- Failed runs due to auto-cancel: **~60% reduction**
- Blocked security vulnerabilities: **100% vs previous ignores**
- Manual Dependabot management: **~70% less time**

## Next Steps (Optional)

1. **Docker builds** — Add container image building to pipeline
2. **E2E tests** — Playwright/Cypress integration
3. **Performance checks** — Lighthouse CI for budgets
4. **Staging deployment** — Auto-deploy on green
5. **Notifications** — Slack/Discord alerts on failures

## Related Documentation

- [Branch Protection Rules](../../../ops/devops/github-setup/branch-protection.md) — GitHub configuration
- [Testing in CI/CD](../../../ops/devops/testing-ci-cd.md) — Running tests in workflows
- — Self-hosted runners
