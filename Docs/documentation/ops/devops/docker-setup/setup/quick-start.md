# Docker Setup Quick Start

## 🚀 Quick Start (Local Development)

### Prerequisites

- Docker & Docker Compose installed
- Ports 5000 (Backend) and 5173 (Frontend) available

### Start the Application

```bash
make start   # = cd App && docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
```

`docker-compose.yml` publishes no host ports. The local ports (127.0.0.1 only)
come from `App/docker-compose.dev.yml`, which is never loaded automatically:
the Makefile passes it explicitly, and `App/.env` (copied from
`App/.env.example`) sets `COMPOSE_FILE=docker-compose.yml:docker-compose.dev.yml`
so plain `docker compose ...` calls inside `App/` use it too. A personal
`App/docker-compose.override.yml` stays ignored by version control; the
Makefile adds it on top when it exists.

**Access:**

- **Frontend:** <http://localhost:5173>
- **Backend API:** <http://localhost:5000/apidocs> (Swagger UI)
- **Backend Health:** <http://localhost:5000/health>

### View Logs

```bash
# All services
docker compose logs -f

# Backend only
docker compose logs -f backend

# Frontend only
docker compose logs -f frontend
```

### Stop Services

```bash
docker compose down
```
