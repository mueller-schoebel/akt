# Backend Testing - CI/CD

This document describes CI/CD testing setup and expectations.

## GitHub Actions workflow

File: `.github/workflows/tests.yml`

Triggers on:

- push to `main`, `dev`
- pull_request

## backend-tests job steps

1. Checkout code
2. Setup Python 3.13
3. Install dependencies:
   - `pip install -r requirements-dev.txt` (pytest and pytest-cov are dev-only, see `Docs/guides/setup/backend/dependency-locking.md`)
4. Setup DB and apply migrations:
   - `flask db upgrade`
5. Run tests with coverage:
   - `pytest tests/ -v --cov=app --cov-report=term --cov-report=xml --cov-report=html`
6. Upload coverage to codecov
7. Upload artifacts

## CI environment variables

```yaml
env:
  FLASK_ENV: testing
  SECRET_KEY: test-secret-key-for-ci-${{ github.run_id }}
  JWT_SECRET_KEY: test-jwt-secret-for-ci-${{ github.run_id }}
  DATABASE_URL: sqlite:///test_${{ github.run_id }}.db
```
