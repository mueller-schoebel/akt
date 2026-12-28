# Database Seeding with Test Data

**TL;DR**: Use `flask seed` to populate the database with realistic test data (10 donators, 20 items, 30 customers, 100 winning numbers). Default year: 2025. Admin credentials: `admin` / whatever `ADMIN_PASSWORD` is set to in your `.env`.

> `flask seed` requires `ADMIN_PASSWORD` to be set — the admin password is no longer hardcoded in `scripts/seed.py` (AT-62), so the command fails fast with a clear error if it's missing instead of silently seeding a public credential.

## Quick Start

```bash
# Seed database with default test data (year 2025)
flask seed

# Seed with custom year
flask seed --year 2026

# Clear all data (reverse dependency order)
flask seed --clear

# Clear + re-seed in one command
flask seed --clear && flask seed --force
```

## What Gets Seeded

| Entity              | Count | Purpose                                    |
| ------------------- | ----- | ------------------------------------------ |
| **Admin User**      | 1     | `admin` / value of `ADMIN_PASSWORD`       |
| **Year Context**    | 1     | Multi-tenant scope (configurable)          |
| **Donators**        | 10    | Realistic German businesses                |
| **Items (Prizes)**  | 20    | Distributed across 4 categories            |
| **Blocks**          | 3     | Bundled prize packages                     |
| **Customers**       | 30    | German names + addresses                   |
| **Winning Numbers** | 100   | Distributed 1-100 per customer             |

### Prize Categories

- **Standard**: All 24 days (no restrictions)
- **Early**: Days 1-10 (Adventskalender, Nikolaus-Paket)
- **Mid**: Days 10-20 (Wellness, Weinpaket)
- **Late**: Days 20-24 (Weihnachtsessen, Silvester-Paket)
- **Blocks**: Bundled prizes (Wellness-Paket, Gourmet-Abend, Sport-Fitness)

## Development Workflow

```bash
flask db upgrade          # Initialize database
flask seed --force        # Seed with test data
flask run                 # Start backend
# Login at http://localhost:5000/apidocs
# Username: admin | Password: value of ADMIN_PASSWORD in App/Backend/.env
```

## Production Setup

Production seeding requires explicit confirmation:

```bash
export FLASK_ENV=production
flask seed   # Asks for confirmation

# Or skip confirmation (use caution)
flask seed --force
```

## Old Commands (Deprecated)

```bash
# ❌ Don't use these anymore
python load_testdata.py
flask seed-db
```

Replace with `flask seed` (above).

## Verify Seeding

### Check Database

```bash
flask shell
>>> from app.models import Customer, Item, Block
>>> Customer.query.count()   # Should be 30
>>> Item.query.count()       # Should be 20
>>> Block.query.count()      # Should be 3
>>> exit()
```

### Test API

```bash
# Get JWT token
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"<ADMIN_PASSWORD>"}'

# Use token for subsequent API calls (see Swagger UI)
```

### Run Draw

```python
from app.services import DrawService
from app.algorithm import RealisticDrawAlgorithm

service = DrawService(RealisticDrawAlgorithm())
results = service.run_draw(2025)
print(f"Assigned {len(results)} prizes")
```

## Common Issues

| Issue                           | Solution                                     |
| ------------------------------- | -------------------------------------------- |
| "No such table"                 | `flask db upgrade` first, then `flask seed`  |
| "Foreign key constraint failed" | `flask seed --clear && flask seed --force`   |
| ImportError                     | `cd App/Backend` + `export FLASK_APP=app.py` |

For more troubleshooting, see [Backend Troubleshooting](../backend/backend-troubleshooting.md).

## Security Notes

- ⚠️ **Never use seeded data in production without review**
- ⚠️ **Never use the `ADMIN_PASSWORD` value from `.env.example` outside local development** (publicly known)
- ⚠️ **Production seeding requires confirmation**
- ✅ Passwords hashed with bcrypt
- ✅ Input validation applied to all seeded data

## Customization

To modify seeded data, edit `App/Backend/seed.py`:

```python
def seed_donators(year_context):
    """Customize donators here"""
    donators = [
        {'name': 'Your Business', 'email': 'info@business.example'},
        # ...
    ]
```

For detailed customization (seeding order, entity dependencies), see [seeding-strategy.md](seeding-strategy.md).

## References

- [Flask CLI Documentation](https://flask.palletsprojects.com/en/latest/cli/)
- [Database Setup Guide](database-setup.md)
- [Backend Troubleshooting](../backend/backend-troubleshooting.md)
