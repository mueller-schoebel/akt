# Security Incident Response

Process for identifying, responding to, and resolving security vulnerabilities.

## Vulnerability Detection

### Automated Detection

Vulnerabilities are detected through:

- **npm audit**: Local dependency scan
- **GitHub Actions**: Daily automated security audits
- **Dependabot**: Continuous monitoring for new advisories
- **Code review**: Manual security assessment in pull requests

### When a Vulnerability is Found

1. **Identify the scope:**

   ```bash
   npm audit
   ```

   This shows severity level:
   - 🔴 **Critical**: Fix immediately
   - 🟠 **High**: Fix within 24-48 hours
   - 🟡 **Medium**: Fix within 1 week
   - 🟢 **Low**: Fix within 1 month

2. **Find the affected package:**

   ```bash
   npm audit --all
   ```

   Shows dependency tree and which packages introduce the vulnerability.

## Patching Process

### For Published Security Patches

```bash
# Check available updates
npm outdated

# Update the vulnerable package
npm install --save-exact <package-name>@<fixed-version>

# Run security audit again
npm audit

# If still vulnerable, try auto-fix
npm audit fix --force  # Use only after manual review
```

### For Withheld Patches

If no published patch exists:

1. **Report to maintainer** — File issue on package's GitHub
2. **Use alternative package** — Find a maintained replacement
3. **Implement workaround** — If neither option available
4. **Isolate impact** — Limit vulnerable code exposure

### Testing After Patch

After applying a security update:

```bash
# Run full test suite
npm run test:run

# Build and verify
npm run build

# Manual smoke test locally
npm run dev
```

## Supply-Chain Security

### Third-Party Dependencies

Before adding new dependencies:

1. **Check maintenance status:**
   - Last update within 6 months?
   - Active issue responses?
   - Regular releases?

2. **Verify popularity:**
   - > 1M weekly downloads?
   - Established project?

3. **Review license:**
   - Compatible with project license?
   - No problematic clauses?

4. **Assess risk:**
   - Minimal dependencies required?
   - Known security issues?

### Dependency Removal

Remove dependencies that:

- Are no longer used
- Haven't been updated in > 1 year
- Have known critical vulnerabilities with no fix
- Are unpopular or abandoned

## Environment Variable Security

### Safe Practices

✅ **Do:**

- Store all secrets in `.env` (not committed)
- Use `.env.example` with placeholder values
- Validate environment variables on startup
- Rotate secrets regularly (API keys, tokens)

❌ **Don't:**

- Hardcode secrets in source code
- Log secrets or sensitive data
- Pass secrets in URLs or query parameters
- Commit `.env` files to git

### Secret Rotation

For API keys, tokens, and credentials:

1. **Generate new secret** from service provider
2. **Test with new secret** in staging
3. **Deploy to production**
4. **Revoke old secret** after verification
5. **Document rotation** in change log

## Escalation

### When to Escalate

- 🔴 Critical vulnerabilities in production
- Multiple related vulnerabilities
- Suspected active exploitation
- Data breach or unauthorized access

### Escalation Process

1. **Document the incident** (what, when, scope)
2. **Notify stakeholders** (team lead, security contact)
3. **Create incident ticket** (if tracking system exists)
4. **Implement immediate mitigation** (disable feature, rollback)
5. **Post-mortem analysis** (what happened, why, prevention)

## Related Documentation

- [Dependency Pinning](../dependency-management/dependency-pinning.md)
- [Secure Installation & Updates](../dependency-management/installation.md)
- [Frontend Quality Checks](./code-quality/frontend-quality.md)
- [Backend Quality Checks](./code-quality/backend-quality.md)
