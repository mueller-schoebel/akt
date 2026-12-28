# Secure Installation & Updates

How to safely install and update dependencies with fixed versions.

## Installing Dependencies

### First-Time Setup

```bash
cd Frontend
npm install
```

This reads `package-lock.json` and installs exact versions.

### Adding New Dependencies

**Always use `--save-exact`:**

```bash
# Runtime dependency
npm install --save-exact react@latest

# Dev dependency
npm install --save-dev --save-exact @types/react@latest
```

The `.npmrc` file has `save-exact=true`, so this happens automatically.

### CI/CD Installation

Always use `npm ci` (clean install) in production:

```bash
# Installs exact versions from package-lock.json
npm ci --only=production

# (Don't use: npm install)
```

`npm ci` is faster, more reliable, and enforces exact versions.

## Updating Dependencies

### Check for Updates

```bash
# See which packages are outdated
npm outdated

# Shows: current → latest, with severity
```

### Security Updates

For critical vulnerabilities:

```bash
# Let Dependabot handle this automatically
# Or manually:
npm update <package-name>
npm audit fix
git commit -am "security: update <package> for CVE-XXXX"
```

Always test after security updates:

```bash
npm run test
npm run build
```

### Feature Updates

For minor/patch improvements:

1. **Review changelog**
2. **Update individually:**

   ```bash
   npm install --save-exact react@19.2.0
   ```

3. **Test thoroughly:**

   ```bash
   npm run test
   npm run build
   ```

4. **Commit with message:**

   ```bash
   git commit -am "deps: update react from 19.1.1 to 19.2.0"
   ```

### Major Version Updates

Major updates may have breaking changes:

1. **Read migration guide** from package documentation
2. **Update in feature branch:**

   ```bash
   git checkout -b feat/update-react-v20
   npm install --save-exact react@20.0.0
   ```

3. **Fix breaking changes** in code
4. **Run full test suite:**

   ```bash
   npm run test
   npm run build
   ```

5. **Create PR for code review**

## Regular Maintenance

### Weekly Checks

```bash
# Check for vulnerabilities
npm audit

# Check for outdated packages
npm outdated
```

### Monthly Audits

```bash
# Comprehensive security review
npm audit
npm ls              # Full dependency tree
npm outdated        # See what's stale
```

### When to Update

- ⚠️ **Critical vulnerabilities**: Immediately
- 🔴 **High vulnerabilities**: Within 48 hours
- 🟡 **Medium vulnerabilities**: Within 1 week
- 🟢 **Low vulnerabilities**: Within 1 month
- 📦 **Feature updates**: As needed (test first)

## Troubleshooting

### Dependency Conflict

```bash
# Clean install from scratch
rm -rf node_modules package-lock.json
npm install
```

### Broken Build After Update

```bash
# Rollback to last working version
git checkout HEAD~1 -- package.json package-lock.json
npm install
```

### Audit Shows Vulnerabilities But Update Fails

```bash
# Check the issue
npm audit --all

# Try auto-fix
npm audit fix

# If that fails, it's a breaking change — needs manual update
```

## Related Documentation

- [Dependency Pinning](dependency-pinning.md)
- [Automated Security Checks](automated-checks.md)
-
