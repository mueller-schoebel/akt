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

## Tests or Logins Fail With "The token is not yet valid (iat)"

**Problem:** Single requests answer 401 with `The token is not yet valid (iat)`, mostly in long test runs. Seen on WSL2.

**Cause:** The host clock is stepped backwards between issuing and checking the token. PyJWT reads the wall clock for
both and allows no difference by default.

**Check** (Linux with `systemd-timesyncd`):

```bash
timedatectl timesync-status   # healthy: offset in milliseconds, poll interval grows beyond 32 s
journalctl -u systemd-timesyncd --since today
```

An offset of more than 0.4 s with the poll interval stuck at 32 s means the clock is being stepped over and over.

**Solution:** Restart the host clock: on Windows run `wsl --shutdown` and start WSL again. If it comes back, make sure
only one service sets the time.

The tests tolerate 5 s (`TestingConfig.JWT_DECODE_LEEWAY`, issue #96). Development and production keep no leeway, so
on such a host a local login can still fail once; retry it after fixing the clock.

## Related Documentation

- [Backend Setup](backend-setup.md)
- [Database Setup](../database/database-setup.md)
- [Common Setup Issues](../common-setup-issues.md)
