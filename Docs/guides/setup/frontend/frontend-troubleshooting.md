# Frontend Troubleshooting

Common issues when setting up or running the React frontend.

## Node Version Too Old

**Problem:** `The engine "node" is incompatible`

**Solution:**

```bash
# Check current version
node --version

# Install Node 18+
# Download from https://nodejs.org/
```

## Dependencies Won't Install

**Problem:** `npm ERR! Could not resolve dependency`

**Solution:**

```bash
# Clean install
rm -rf node_modules package-lock.json
npm install

# Or clear npm cache
npm cache clean --force
npm install
```

## Port 5173 Already in Use

**Problem:** `EADDRINUSE: address already in use :::5173`

**Solution:**

```bash
# Kill process on port 5173
netstat -ano | findstr :5173
taskkill /PID <PID> /F

# Or use different port
npm run dev -- --port 3000
```

## Frontend Can't Reach Backend

**Problem:** `Failed to fetch from http://localhost:5000`

**Solution:**

1. Verify backend is running:

   ```bash
   curl http://localhost:5000/health
   ```

2. Check `.env` API URL:

   ```env
   VITE_API_BASE_URL=http://localhost:5000
   ```

3. Check CORS configuration in backend `.env`

4. Restart frontend dev server after `.env` changes

## Environment Variables Not Loaded

**Problem:** `VITE_API_BASE_URL is not defined`

**Solution:**

1. Verify `.env` exists in `App/Frontend/`
2. Verify variable name starts with `VITE_`:

   ```env
   VITE_API_BASE_URL=http://localhost:5000
   ```

3. Restart dev server (changes to `.env` require restart)

   ```bash
   # Stop npm (Ctrl+C)
   npm run dev
   ```

## Related Documentation

- [Frontend Setup](frontend-setup.md)
- [Common Setup Issues](../common-setup-issues.md)
