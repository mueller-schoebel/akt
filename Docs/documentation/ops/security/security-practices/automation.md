# Automated Security Monitoring

GitHub Actions and Dependabot configuration for continuous security.

## GitHub Actions Security Workflow

Automated security checks on every commit, pull request, and daily schedule.

### Workflow Trigger Points

**On every push:**

```yaml
on:
  push:
    branches: [main, develop]
```

**On every pull request:**

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened]
```

**Daily scheduled audit:**

```yaml
schedule:
  - cron: '0 6 * * *' # Daily at 6 AM UTC
```

### Security Checks in CI/CD

Each workflow run executes:

1. **Dependency installation** (exact versions)

   ```bash
   npm ci
   ```

2. **Linting** (code style)

   ```bash
   npm run lint
   ```

3. **Tests** (functionality)

   ```bash
   npm run test:run
   ```

4. **Type checking** (static analysis)

   ```bash
   tsc --noEmit
   ```

5. **Security audit** (vulnerabilities)

   ```bash
   npm audit
   ```

Workflow blocks merging if any check fails.

### Pull Request Dependency Review

GitHub automatically reviews dependencies in PRs:

- Scans newly added packages
- Checks for known vulnerabilities
- Reports license compatibility
- Blocks merge if high-risk packages detected

## Dependabot Configuration

Automated dependency updates and security patches.

### Setup

`.github/dependabot.yml`:

```yaml
version: 2
updates:
  - package-ecosystem: 'npm'
    directory: '/App/Frontend'
    schedule:
      interval: 'weekly'
    open-pull-requests-limit: 5
```

### Update Types

**Security updates** (critical vulnerabilities):

- Scanned daily
- Merged by hand after green CI
- High priority

**Dependency updates** (minor/patch):

- Scanned weekly
- Require manual review
- Grouped by type

**Major updates**:

- Only on demand
- Require code review for breaking changes

### PR Automation

Dependabot automatically:

- Creates separate PRs for each update
- Adds appropriate labels
- Includes changelog summary
- Runs full CI/CD validation
- Reports compatibility issues

## Monitoring & Alerts

### GitHub Security Alerts

Enable in repository settings:

- ✅ **Dependabot alerts**: Notify on vulnerabilities
- ✅ **Code scanning**: Enable CodeQL analysis
- ✅ **Secret scanning**: Detect hardcoded secrets

### Audit Reports

Generate audit reports:

```bash
npm audit --json > audit-report.json
```

Review weekly for trends:

- New vulnerabilities
- Update backlog
- License changes

## Local Development

Developers should run security checks locally before pushing:

```bash
# Before commit
npm run lint
npm run test:run
tsc --noEmit
npm audit

# Before push
npm audit fix --force  # Only after review
```

See [Frontend Quality Checks](./code-quality/frontend-quality.md) and [Backend Quality Checks](./code-quality/backend-quality.md) for quality check requirements.

## Incident Response Integration

When automated checks detect vulnerabilities:

1. **Immediate notification** (email/Slack if configured)
2. **Automated PR creation** (Dependabot)
3. **Manual review** (security team)
4. **Merge and deploy** (after approval and testing)

See [Incident Response](./incident-response.md) for detailed incident handling.

## Related Documentation

- [Dependency Pinning](../dependency-management/dependency-pinning.md)
- [Automated Security Checks (Dependency Management)](../dependency-management/automated-checks.md)
- [Frontend Quality Checks](./code-quality/frontend-quality.md)
- [Backend Quality Checks](./code-quality/backend-quality.md)
- [Incident Response](./incident-response.md)
