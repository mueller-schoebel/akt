# Automated Security Checks

GitHub Actions and Dependabot automation for continuous security monitoring.

## GitHub Actions Security Workflow

Automatic security validation on every push and pull request.

### Daily Audit Checks

```yaml
schedule:
  - cron: '0 6 * * *' # Daily at 6 AM UTC
```

Runs every day to catch newly disclosed vulnerabilities.

### Pull Request Dependency Review

Blocks merging if new dependency vulnerabilities are detected:

- Scans all new packages
- Checks CVE databases
- Validates licenses against an allowlist (see [Dependency Licence Gate](license-gate.md))
- Reports security status

### Build Validation

Every PR must pass:

```bash
npm ci                 # Install exact versions
npm run build         # TypeScript compilation
npm run test          # Test suite
npm audit             # Security audit
```

### What Triggers Checks

- ✅ Code push to any branch
- ✅ Pull request creation/update
- ✅ Daily scheduled run
- ✅ Manual trigger available

## Dependabot Configuration

Automated dependency update PRs with security audits.

### Frequency

- **Security updates**: Daily scans, auto-merge if tests pass
- **Minor/Patch updates**: Weekly scans, manual review needed
- **Major updates**: Only on request

### PR Limits

Maximum 5 open PRs at a time to prevent overwhelm. Prioritizes security fixes.

### Auto-Merge Policy

Only security patches auto-merge after passing CI:

```yaml
auto_merge:
  security-updates: true
  other-updates: false
```

## Current Security Status

**Latest audit result:**

```text
npm audit
found 1 vulnerability (uncritical devDependency) ⚠️
```

> [!NOTE]
> The single remaining vulnerability lies in `node_modules/npm/node_modules/undici` (bundled inside the `npm` package, which is a transitive devDependency of `semantic-release`).
> Since `semantic-release` is used exclusively during the CI release process and is never compiled into the production build or executed at runtime, this vulnerability is classified as **uncritical** and is ignored. Standard runtime audits (`npm audit --production` or `npm audit --omit=dev`) report **0 vulnerabilities**.

**Test suite:**

```text
5/5 Tests passed ✅
```

**Build status:**

```text
TypeScript compilation: ✅
Vite optimization: ✅
Import resolution: ✅
```

## Related Documentation

- [Dependency Pinning](dependency-pinning.md)
- [Secure Installation & Updates](installation.md)
-
