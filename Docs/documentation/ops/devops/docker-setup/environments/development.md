# Development Workflow

> The `docker compose` commands below assume `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`
> in `App/.env` (see `App/.env.example`), so the local dev ports from `App/docker-compose.dev.yml`
> are published. Without it, add `-f docker-compose.yml -f docker-compose.dev.yml` or use the
> Makefile targets (`make start`, `make dev-backend`, ...).

## 🔄 Rebuild After Code Changes

### Code in `Backend/`

```bash
# Rebuild backend
docker compose build backend

# Restart only backend (with new image)
docker compose up -d backend
```

### Code in `Frontend/`

```bash
# Rebuild frontend
docker compose build frontend

# Or with HMR (Hot Reload) – should work automatically:
# Change file in Frontend/src/
# Vite reloads in browser
```
