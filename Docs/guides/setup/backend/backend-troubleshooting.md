# Backend Troubleshooting

Common issues when setting up or running the Flask backend.

## Backend Won't Start

**Problem:** `ModuleNotFoundError: No module named 'flask'`

**Solution:**

1. Verify venv is activated (prompt should show `(venv)`)
2. Reinstall dependencies:

   ```bash
   pip install -r requirements-dev.txt
   ```

## Port 5000 Already in Use

**Problem:** `Address already in use`

**Solution:**

```bash
# Find process using port 5000
netstat -ano | findstr :5000

# Kill process (replace PID with actual process ID)
taskkill /PID <PID> /F

# Or use different port (edit in app.py or config)
```

## Database Errors

**Problem:** `sqlite3.OperationalError: no such table: user`

**Solution:** Reinitialize database:

```bash
cd App/Backend
rm adventskalender.db
rm -rf migrations/
flask db init
flask db migrate -m "Initial migration"
flask db upgrade
```

## CORS Errors

**Problem:** `Access to XMLHttpRequest blocked by CORS`

**Solution:** Check `.env` `CORS_ORIGINS`:

```env
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

Make sure frontend URL is listed.

## Environment Variable Not Loaded

**Problem:** Backend ignores `.env` changes

**Solution:**

```bash
# Restart Python server
# Stop server (Ctrl+C)
python app.py
```

## Related Documentation

- [Backend Setup](backend-setup.md)
- [Database Setup](../database/database-setup.md)
- [Common Setup Issues](../common-setup-issues.md)
