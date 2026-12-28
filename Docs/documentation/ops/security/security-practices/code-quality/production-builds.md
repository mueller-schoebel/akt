# Production Builds & Security

Build validation, security headers, and environment-specific setup for production deployments.

## Clean Build Process

Remove old artifacts and install exact production dependencies:

```bash
# Remove old build artifacts
rm -rf dist node_modules package-lock.json

# Install exact production dependencies
npm ci --only=production

# Build with optimization
npm run build

# Verify build
npm run preview  # Test production build locally
```

## Build Validation

Verify that the production build:

- Contains no dev dependencies
- Has all source maps removed
- Includes security headers (if applicable)
- Passes lighthouse audit

**Check for dev dependencies:**

```bash
# Should be empty
npm ls --omit=peer | grep -i dev
```

**Verify no source maps:**

```bash
# Should find no .map files
find dist -name "*.map"
```

## Environment-Specific Builds

### Development

```bash
npm install           # Installs all deps including dev
npm run dev          # Run with hot-reload
```

### Staging / Production

```bash
npm ci --only=production  # Exact versions, no dev deps
npm run build             # Optimized production build
```

### Environment Variables

Both frontend and backend support `.env` files for environment-specific configuration:

**Frontend** (`App/Frontend/.env`):

```text
VITE_API_URL=https://api.example.com
VITE_AUTH_TIMEOUT=900
```

**Backend** (`App/Backend/.env`):

```text
FLASK_ENV=production
SECRET_KEY=<strong-random-key>
JWT_SECRET_KEY=<strong-random-key>
DATABASE_URL=<production-db-uri>
```

## Security Headers (Backend)

Configure HTTP response headers to prevent common vulnerabilities:

```text
Content-Security-Policy: default-src 'self'
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**What they prevent:**

- **CSP** — XSS attacks (only load resources from your domain)
- **X-Frame-Options** — Clickjacking (prevent embedding in iframes)
- **X-Content-Type-Options** — MIME sniffing vulnerabilities
- **HSTS** — Force HTTPS (protect against downgrade attacks)

## Pre-Deployment Checklist

Before deploying to production:

- [ ] All quality checks pass (`make lint`, `npm run lint`, tests)
- [ ] Change default admin password
- [ ] Update secret keys in `.env` files
- [ ] Set `FLASK_ENV=production`
- [ ] Configure HTTPS and valid domain
- [ ] Update CORS origins to production domains
- [ ] Review security headers configuration
- [ ] Test login and core workflows
- [ ] Verify error logging is enabled
- [ ] Backup database before deployment

See [Deployment Guide](../../../../../guides/setup/environment/deployment.md) for full deployment instructions.
