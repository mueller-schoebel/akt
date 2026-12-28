# Common Setup Issues

Issues that affect both backend and frontend, or span the entire setup process.

## Environment Variable Changes Not Reflected

**Problem:** Changed `.env` but app still uses old values

**Solution:**

- **Backend:** Restart Python server

  ```bash
  # Stop server (Ctrl+C)
  python app.py
  ```

- **Frontend:** Restart npm dev server

  ```bash
  # Stop npm (Ctrl+C)
  npm run dev
  ```

Both require a restart to re-read `.env` files.

## .env Files Accidentally Committed

**Problem:** Sensitive `.env` files are in git history

**Solution:**

```bash
# Remove from git tracking
git rm --cached .env
git rm --cached App/Backend/.env
git rm --cached App/Frontend/.env

# Add to .gitignore (if not already)
# Commit
git commit -m "Remove .env files from tracking"
```

## node_modules or venv in Git

**Problem:** Large directories bloating repository

**Solution:**

```bash
# Add to .gitignore
echo "node_modules/" >> .gitignore
echo "venv/" >> .gitignore

# Remove from tracking
git rm --cached -r node_modules/
git rm --cached -r venv/

git commit -m "Remove node_modules and venv from tracking"
```

## Tests Won't Run

**Backend:**

```bash
# Install pytest and pytest-cov if missing (dev lock)
pip install --require-hashes -r requirements-dev.txt

# Run tests
pytest
```

**Frontend:**

```bash
npm run test:run
```

## Tests Fail After Setup

**Solution:**

1. Restart dev server
2. Clear cache:
   - Backend: Remove `__pycache__/` directories
   - Frontend: `npm cache clean --force`
3. Reinstall dependencies

## Dev Server Very Slow

**Frontend:**

- Close other browser tabs
- Clear browser cache (Ctrl+Shift+Delete)
- Restart npm dev server

**Backend:**

- Check CPU usage (Task Manager or Activity Monitor)
- Close other resource-heavy applications
- Reduce debug logging

## Port 5173 or 5000 Already in Use

**Problem:** The Vite frontend (5173) or Flask backend (5000) was terminated, but the process was not cleanly released, blocking the port.

**Solution:**

Run the following command from the root directory to locate and kill the orphaned processes holding onto the ports:

```bash
make clean-ports
```

## PostgreSQL IntegrityError / NotNullViolation on id

**Problem:** Adding database records results in a `psycopg2.errors.NotNullViolation: null value in column "id" of relation "..." violates not-null constraint`.

**Solution:**

This happens when a migration has been written using raw SQLite SQL (`id INTEGER PRIMARY KEY`) instead of Alembic/SQLAlchemy dialect-aware column creation. SQLite handles this as autoincrement, but PostgreSQL treats it as a plain integer requiring an explicit value.

To fix existing tables, create the missing sequence and set it as the default value:

```sql
CREATE SEQUENCE IF NOT EXISTS table_name_id_seq;
ALTER TABLE table_name ALTER COLUMN id SET DEFAULT nextval('table_name_id_seq');
SELECT setval('table_name_id_seq', coalesce(max(id), 0) + 1, false) FROM table_name;
```

For future migrations, avoid raw SQL table creation and use Alembic's `op.create_table()` which automatically handles postgres sequences.

## Still Need Help?

1. **Read the error carefully** — Error messages often describe the exact problem
2. **Search online** — Search on GitHub issues or Stack Overflow
3. **Create an issue:** [https://github.com/MaxNize/AdventskalenderTombola/issues](https://github.com/MaxNize/AdventskalenderTombola/issues)

Include in issue:

- Full error message (copy-paste)
- Steps to reproduce
- Your system info (OS, Node version, Python version)
- What you've already tried

## Related Documentation

- [Backend Troubleshooting](./backend/backend-troubleshooting.md)
- [Frontend Troubleshooting](./frontend/frontend-troubleshooting.md)
- [Testing](./testing/testing.md)
