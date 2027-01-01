# Deployment Guide

## Development Setup

### Backend

```bash
cd App/Backend
cp .env.example .env
# Development values are usually OK
```

### Frontend

```bash
cd App/Frontend
cp .env.example .env
# Development values are usually OK
```

## Production Deployment

### Backend Configuration

**Option 1: Environment Variables**

- Set variables directly in server/container environment
- Use deployment platform's environment variable management
- Example for Docker:

```dockerfile
ENV SECRET_KEY=your-production-secret-key
ENV DATABASE_URL=postgresql://...
```

**Option 2: Secure Secret Management**

- AWS Secrets Manager
- Azure Key Vault
- HashiCorp Vault
- Kubernetes Secrets

**Production Requirements:**

- Use PostgreSQL instead of SQLite
- Generate strong, random secrets
- Use production-grade CORS origins
- Set appropriate JWT token expiry times

### Frontend Configuration

**Build-time Configuration:**

```bash
# Build with production variables
cd App/Frontend
npm run build
```

**Runtime Configuration:**

- Set `VITE_API_BASE_URL` to production backend URL
- Ensure API timeout is appropriate for production
- Update app name/version if needed

**Deployment Notes:**

- Docker image: variables are read at container start; recreate the container after a change
- Plain `npm run build`: variables are embedded at build time, so rebuild after a change
- API_BASE_URL must point to production backend

## Environment-Specific Configuration

### Development

- Use local database (SQLite)
- Use default CORS origins
- Shorter JWT expiry for easier testing
- Default admin user for development

### Staging

- Use staging database
- Restricted CORS origins
- Medium JWT expiry times
- Test data and configurations

### Production

- Production database (PostgreSQL)
- Strict CORS origins
- Long JWT expiry times
- No default admin user
- Secure secret management
- Monitoring and logging enabled

## Migration from Development to Production

1. **Review all secrets** - Generate new production secrets
2. **Update database URL** - Switch from SQLite to PostgreSQL
3. **Configure CORS** - Set production frontend URLs
4. **Update API URLs** - Point frontend to production backend
5. **Test thoroughly** - Validate all functionality works
6. **Monitor logs** - Check for configuration-related errors

## Troubleshooting

### Common Issues

**Backend can't load .env:**

- Ensure `.env` exists in backend directory
- Check file permissions
- Verify `python-dotenv` is installed

**Frontend API calls fail:**

- Check `VITE_API_BASE_URL` is correct
- Verify backend CORS configuration
- Check network connectivity

**Secrets not working:**

- Ensure secrets are loaded before app initialization
- Check environment variable names match code expectations
- Verify secret values are correct
