# Services Architecture

## 🏗️ Services Architecture

### Backend Service (`advent-backend`)

- **Image:** `app-backend` (based on `Backend/Dockerfile`)
- **Port:** 5000
- **Environment:**
  - `FLASK_ENV=development`
  - `DATABASE_URL=sqlite:////data/adventskalender.db` (persistent volume)
  - `.env` loaded from `Backend/.env`
- **Volume:** `backend_data:/data` (SQLite DB, migrations)

### Frontend Service (`advent-frontend`)

- **Image:** `app-frontend` (based on `Frontend/Dockerfile`)
- **Port:** 5173
- **Environment:**
  - `VITE_API_BASE_URL=http://backend:5000` (internal DNS resolution)
  - `.env` loaded from `Frontend/.env`
- **Dependency:** Waits for backend startup

### Network

- **Type:** External (must exist beforehand)
- **Name:** `proxy-tier` (configurable in `App/.env`)
- **Purpose:** Services can communicate with each other; external proxy/Traefik can connect
