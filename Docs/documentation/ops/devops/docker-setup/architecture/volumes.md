# Volumes & Persistence

## 📦 Volumes & Persistence

### `backend_data` Volume

Stores SQLite database:

```bash
# Location on host (Docker managed)
docker volume inspect app_backend_data

# Or: Check backend container directory
docker exec advent-backend ls -la /data
```
