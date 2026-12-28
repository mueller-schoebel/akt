# Authentication Setup Guide

This guide contains authentication-specific setup notes.

## Focus

Use the general project setup in `Docs/guides/setup.md` for common actions (venv, npm install, env copy, start servers).

## Auth-specific configuration

Ensure the following values are set in `App/Backend/.env`:

```env
SECRET_KEY=<your-secret>
JWT_SECRET_KEY=<your-jwt-secret>
```

Also set tenanting and auth policy values as required:

```env
DATABASE_URL=sqlite:///adventskalender.db
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

## Auth-specific behavior

- Default admin credentials are only for bootstrap, must be rotated.
- Login, refresh, logout flows must follow `Docs/documentation/specs/platform/auth/authentication.md`.
- Auth routes should be protected by the application auth middleware.

## Production notes

- Set `FLASK_ENV=production` for backend.
- Use a production server like Gunicorn and ensure SSL is enforced.
- Verify token lifetimes and revocation work properly.
