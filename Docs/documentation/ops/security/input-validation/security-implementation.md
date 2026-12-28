# Security Implementation Guide

Code examples and implementation instructions for production hardening (see [production-hardening.md](production-hardening.md) for specs).

## HTTPS Enforcement

```python
if not app.debug:
    sslify = SSLify(app, permanent=True)
```

**Why**: Prevents man-in-the-middle attacks, encrypts all traffic.

## Security Headers Implementation

```python
@app.after_request
def add_security_headers(response):
    # Prevent MIME type sniffing
    response.headers['X-Content-Type-Options'] = 'nosniff'

    # Prevent clickjacking
    response.headers['X-Frame-Options'] = 'DENY'

    # XSS protection
    response.headers['X-XSS-Protection'] = '1; mode=block'

    # HSTS - Force HTTPS
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'

    # Content Security Policy
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self' 'unsafe-inline'"

    return response
```

## Environment Variables Setup

```bash
# .env.production
JWT_SECRET_KEY=your-super-secure-random-key-here
DATABASE_URL=postgresql://user:password@host:5432/dbname
CORS_ORIGINS=https://yourdomain.com,https://www.yourdomain.com
FLASK_ENV=production
DEBUG=false
SECRET_KEY=another-super-secure-random-key
```

**Generate secure keys:**

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## Database Security Configuration

```python
# Use connection pooling
SQLALCHEMY_ENGINE_OPTIONS = {
    'pool_pre_ping': True,
    'pool_recycle': 300,
}

# PostgreSQL specific (recommended)
DATABASE_URL = 'postgresql://user:password@host:5432/dbname'
```

## Rate Limiting Implementation

```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"]
)

# Specific limits
@app.route('/api/auth/login')
@limiter.limit("5 per minute")
def login():
    pass
```

## Logging & Monitoring Setup

```python
import logging
from logging.handlers import RotatingFileHandler

# Security event logging
security_logger = logging.getLogger('security')
security_logger.setLevel(logging.INFO)
handler = RotatingFileHandler('security.log', maxBytes=10000000, backupCount=5)
security_logger.addHandler(handler)

# Log security events
def log_security_event(event_type, user_id=None, details=None):
    security_logger.info(f'{event_type}: user={user_id}, details={details}')
```

## Session Security Configuration

```python
class ProductionConfig(Config):
    SECRET_KEY = os.getenv('SECRET_KEY')
    SESSION_COOKIE_SECURE = True      # HTTPS only
    SESSION_COOKIE_HTTPONLY = True    # Prevent XSS access
    SESSION_COOKIE_SAMESITE = 'Lax'   # CSRF protection
    PERMANENT_SESSION_LIFETIME = 3600 # 1 hour
    REMEMBER_COOKIE_SECURE = True
    REMEMBER_COOKIE_HTTPONLY = True
```

## Input Validation Hardening

Validate against JSON schema to prevent malformed requests:

```python
def validate_request_data(data, schema):
    """Validate request data against JSON schema"""
    try:
        validate(instance=data, schema=schema)
        return True
    except ValidationError as e:
        log_security_event('INVALID_INPUT', details=str(e))
        return False

# API endpoint protection
user_schema = {
    "type": "object",
    "properties": {
        "username": {"type": "string", "minLength": 3, "maxLength": 50},
        "email": {"type": "string", "format": "email"},
        "password": {"type": "string", "minLength": 8}
    },
    "required": ["username", "email", "password"]
}
```

## Dependency Security Commands

```bash
# Regular updates
pip install --upgrade -r requirements.txt

# Security audit
pip install safety
safety check

# Dependency vulnerability scanning
pip install pip-audit
pip-audit
```

## Backup & Recovery Implementation

```python
# Automated database backups
# Implement backup strategy with encryption
# Test restore procedures regularly
```

## Quick Implementation Checklist

Use this checklist when implementing security hardening:

### HTTPS & Transport

- [ ] SSL certificate installed
- [ ] HTTPS redirect configured
- [ ] HSTS headers added

### Headers & Cookies

- [ ] Security headers implemented
- [ ] Session cookies secured
- [ ] CSRF protection enabled

### Authentication & Authorization

- [ ] JWT secrets configured
- [ ] Password policies enforced
- [ ] Rate limiting active

### Monitoring & Logging

- [ ] Security event logging
- [ ] Audit trails enabled
- [ ] Monitoring alerts configured

### Dependencies & Maintenance

- [ ] Dependencies updated
- [ ] Security scanning enabled
- [ ] Backup procedures tested
