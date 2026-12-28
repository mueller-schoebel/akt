# Dependency Pinning & Fixed Versions

Securing the supply chain by pinning dependencies to exact versions.

## Why Fixed Versions Matter

### Supply-Chain Attack Prevention

Relative versions (`^`, `~`) allow automatic updates that can contain malicious code:

```json
// ❌ UNSAFE: Can auto-install compromised updates
"react": "^19.1.1"   // Installs 19.2.0, 19.3.0, etc. automatically
"axios": "~1.12.2"   // Installs 1.12.3, 1.12.4, etc. automatically
```

If an attacker compromises a minor/patch version, it's deployed immediately.

### Deterministic Builds

Fixed versions ensure identical builds across environments:

```json
// ✅ SAFE: Exact same version everywhere
"react": "19.1.1"
"axios": "1.12.2"
```

Same code in dev/staging/production = easier debugging.

### Controlled Updates

Every dependency update becomes an explicit decision, not an accident:

1. Developer chooses to update
2. Reviews changes and tests
3. Commits version bump to git
4. CI/CD validates

## Implementation

### Frontend (.npmrc)

```ini
# Force exact versions on new installs
save-exact=true

# Deterministic builds
package-lock=true

# Security settings
audit=true
fund=false
```

### Install New Dependencies

```bash
# Runtime dependency with exact version
npm install --save-exact react

# Dev dependency with exact version
npm install --save-dev --save-exact @types/react
```

### CI/CD Installation

```bash
# Use package-lock.json for exact restoration
npm ci --only=production
```

Never use `npm install` in CI — always use `npm ci`.

## Current Status

**Frontend security audit:**

```bash
npm audit
found 1 vulnerability (uncritical devDependency) ⚠️
```

> [!NOTE]
> The single remaining vulnerability is nested inside the bundled dependencies of `npm` (a transitive devDependency of `semantic-release`). Since it is only used during the release process in CI and is never shipped to production, it is considered **uncritical**. Audits of production dependencies (`npm audit --production` or `npm audit --omit=dev`) show **0 vulnerabilities**.

All dependencies pinned to exact versions. Updates managed explicitly via pull requests.

## Related Documentation

- [Automated Security Checks](automated-checks.md)
- [Secure Installation & Updates](installation.md)
-
