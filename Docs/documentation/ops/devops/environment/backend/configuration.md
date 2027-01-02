# Backend Environment Configuration

> [!NOTE]
> **AI TL;DR**
>
> - **Purpose**: Configure backend settings, databases, secrets, and environment mode for the Flask server.
> - **Most Important Rule**: In `production` mode (`FLASK_ENV=production`), registration is automatically disabled (`REGISTRATION_ENABLED=False`) and Swagger UI is deactivated.
> - **Key Files**: [app/config/config.py](../../../../../../App/Backend/app/core/config/config.py), [app/routes/auth_routes.py](../../../../../../App/Backend/app/features/membership/auth/api/routes.py), [App/Backend/.env](../../../../../../App/Backend/.env.example)

## Configuration File Location

Backend environment variables are configured in `App/Backend/.env`.

## Required Variables

```env
# Flask Configuration
FLASK_APP=app.py
FLASK_ENV=development  # 'development', 'testing', or 'production'

# Security Keys - CHANGE IN PRODUCTION!
SECRET_KEY=your-secret-key-here-change-in-production
JWT_SECRET_KEY=your-jwt-secret-key-here-change-in-production

# Database
DATABASE_URL=sqlite:///adventskalender.db

# JWT lifetimes are fixed in code (access 15 min, refresh 7 days, AT-285).
# Refresh-token cookie (see specs/platform/auth/authentication.md):
# AUTH_COOKIE_SECURE=false      # only for plain-http local dev; default true (false in development)
# AUTH_COOKIE_SAMESITE=Strict   # keep Strict while SPA and API are same-site
# Also used for the customer PWA cookie (customer_refresh_token, #996).
# Session caps in whole seconds; a non-integer or <= 0 value is ignored with a warning:
# AUTH_SESSION_MAX_AGE=2592000      # admin app, absolute session lifetime (default 30 days)
# CUSTOMER_SESSION_MAX_AGE=2592000  # customer PWA, absolute session lifetime (default 30 days)
# AUTH_REFRESH_REUSE_GRACE=10       # multi-tab refresh race window (default 10 s)

# Admin User (Development/Testing only)
# Default admin user created automatically in dev/test environments
# In production, create admin user manually via CLI
ADMIN_PASSWORD=<choose-an-admin-password>

# CORS Origins (comma-separated frontend URLs)
CORS_ORIGINS=http://localhost:5173,http://localhost:3000

# Registration (Optional - defaults to True)
# When set to False, user registration endpoints are locked
REGISTRATION_ENABLED=True
```

## Environment Profiles

The backend determines its profile via `FLASK_ENV`. Only the three names below are accepted, in exactly this spelling. Any other value, including an empty one, stops the start with an error. If the variable is not set at all, the backend uses `development`, so every deployment must set `FLASK_ENV=production` (`App/docker-compose.yml` does this for the backend container).

### Development (`development`)

- Debugging enabled
- Swagger API documentation enabled
- Autocreates default admin user
- User registration is **enabled**

### Testing (`testing`)

- Used for running tests
- In-memory database
- User registration is **enabled**

### Production (`production`)

- Debugging disabled
- Swagger API documentation disabled
- Registration is **disabled** (`REGISTRATION_ENABLED` is set to `False` in [config.py](../../../../../../App/Backend/app/core/config/config.py))
- Calls to `POST /api/auth/register` return `403 Forbidden`
- No automatic admin user creation (use CLI commands)

## Setup Instructions

```bash
cd App/Backend
cp .env.example .env
# Edit .env and set secure values
```

## Technical Details

- Backend uses `python-dotenv` to load `.env` at runtime.
- Profiles are configured in [config.py](../../../../../../App/Backend/app/core/config/config.py).
- Production environments enforce strict validation and fail-fast checks if required secrets are missing.
