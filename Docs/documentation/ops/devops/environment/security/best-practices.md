# Security Best Practices

## Why Separate .env Files?

### Security Benefits

1. **Backend secrets remain backend-exclusive**
   - Frontend cannot access sensitive backend configuration
   - Clear separation of security domains

2. **Frontend variables are public**
   - All Vite variables are embedded in the browser bundle
   - Frontend configuration is visible to end users

### Separation of Concerns

- Each service manages its own configuration
- Backend and frontend can be deployed independently
- Different environments per service (dev/staging/prod)

### Containerization Benefits

- Each container has its own secrets
- Easier for Docker/Kubernetes deployments
- Proper secret isolation

## Security Guidelines

### Backend Secrets

- Use strong, random keys (minimum 32 characters)
- Generate secrets with cryptographically secure methods
- Never commit real secrets to version control
- Rotate secrets regularly in production
- Use different secrets for each environment

### Frontend Variables

- Only include non-sensitive configuration
- API URLs are acceptable (they're public anyway)
- Never include database credentials, API keys, or secrets
- All frontend variables are visible to users

### Development vs Production

- Development: Use `.env.example` templates
- Production: Use secure secret management systems
- Never use development secrets in production
- Implement proper secret rotation policies

## Secret Management

### Development

```bash
# Generate secure secrets
python -c "import secrets; print(secrets.token_urlsafe(32))"
openssl rand -base64 32
```

### Production

- Use dedicated secret management services
- AWS Secrets Manager, Azure Key Vault, etc.
- Environment variables set by deployment platform
- Never store secrets in code or configuration files

## Validation Checklist

- [ ] Backend secrets are strong and random
- [ ] No secrets in `.env.example` files
- [ ] `.env` files are in `.gitignore`
- [ ] Frontend contains no sensitive data
- [ ] Production uses secure secret management
- [ ] Secrets are rotated regularly
