# Backend Setup & Running

Install Python dependencies and start the Flask development server.

## Virtual Environment

Create and activate a Python virtual environment:

```bash
cd App/Backend

# Create virtual environment (one-time)
python -m venv venv

# Activate virtual environment
# Windows PowerShell:
.\venv\Scripts\Activate.ps1

# Windows CMD:
# .\venv\Scripts\activate.bat

# Unix/MacOS:
# source venv/bin/activate
```

After activation, your prompt should show `(venv)`.

## Install Dependencies

```bash
# With venv activated
pip install --require-hashes -r requirements-dev.txt
```

This installs all Python packages required by the backend, pinned and hash-verified. To change dependencies, see
[Backend Dependency Locking](dependency-locking.md).

## Database Initialization

Initialize the database (one-time):

```bash
flask db init
flask db migrate -m "Initial migration"
flask db upgrade
```

This creates the SQLite database and applies initial schema.

## Start Backend Server

```bash
python app.py
```

**Backend runs at:** [http://localhost:5000](http://localhost:5000)

### Verify Backend is Running

```bash
# In another terminal, test the health endpoint
curl http://localhost:5000/health

# Should return: {"status": "ok"}
```

## API Endpoints

Quick reference of main endpoints:

| Endpoint             | Method | Description        | Auth |
| -------------------- | ------ | ------------------ | ---- |
| `/health`            | GET    | Health check       | ❌   |
| `/api/auth/register` | POST   | Register user      | ❌   |
| `/api/auth/login`    | POST   | Login user         | ❌   |
| `/api/auth/logout`   | POST   | Logout user        | ✅   |
| `/api/auth/refresh`  | POST   | Refresh token      | ✅   |
| `/api/auth/profile`  | GET    | Get user profile   | ✅   |
| `/api/auth/profile`  | PUT    | Update profile     | ✅   |
| `/api/auth/users`    | GET    | List users (admin) | ✅   |
| `/apidocs`           | GET    | Swagger UI (dev)   | ❌   |

### Interactive API Documentation

In development mode, access Swagger UI:

[http://localhost:5000/apidocs](http://localhost:5000/apidocs)

## Development Workflow

### Making Code Changes

```bash
# Edit Python files in App/Backend/app/

# Server auto-reloads on save in development mode
# If not, restart:
python app.py
```

### Running Tests

See [Testing Guide](../testing/testing.md).

### Migrations

When changing database schema:

```bash
# Create new migration
flask db migrate -m "Describe your change"

# Apply migration
flask db upgrade

# View history
flask db history
```

see [Database Setup](../database/database-setup.md) for details.

## Related Documentation

- [Database Setup](../database/database-setup.md)
- [Testing](../testing/testing.md)
- [Backend Troubleshooting](backend-troubleshooting.md)
- [Common Setup Issues](../common-setup-issues.md)
