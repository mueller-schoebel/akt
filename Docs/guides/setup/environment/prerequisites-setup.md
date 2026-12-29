# Prerequisites & Repository Setup

Before starting development, ensure your system meets the requirements and clone the repository.

## System Requirements

- **Node.js** 22, at least 22.22.2 (matching `.nvmrc`, CI and the Docker images)
- **Python** 3.13 or higher (matching CI and the Docker image)
- **npm** 10 (ships with Node 22)
- **Git**

### Verify Versions

```bash
# Check Node.js version
node --version

# Check Python version
python --version

# Check npm version
npm --version

# Check Git version
git --version
```

All should match the version requirements above.

## Clone Repository

```bash
git clone https://github.com/mueller-schoebel/akt.git
cd akt
```

## Environment Configuration Files

### Backend Environment File

Create `.env` in `App/Backend/`:

```bash
cd App/Backend
cp .env.example .env
```

Edit `App/Backend/.env`:

```env
# Flask Configuration
FLASK_APP=app.py
FLASK_ENV=development

# Security Keys - CHANGE IN PRODUCTION!
SECRET_KEY=your-secret-key-here-change-in-production
JWT_SECRET_KEY=your-jwt-secret-key-here-change-in-production

# Database
DATABASE_URL=sqlite:///adventskalender.db

# JWT Token Expiry (in seconds)
JWT_ACCESS_TOKEN_EXPIRES=3600
JWT_REFRESH_TOKEN_EXPIRES=2592000

# CORS Origins (comma-separated frontend URLs)
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

### Frontend Environment File

Create `.env` in `App/Frontend/`:

```bash
cd App/Frontend
cp .env.example .env
```

Edit `App/Frontend/.env`:

```env
# API Configuration
VITE_API_BASE_URL=http://localhost:5000
VITE_API_TIMEOUT=10000

# Application Information
VITE_APP_NAME=AdventskalenderTombola
VITE_APP_VERSION=1.0.0
```

## Related Documentation

- [Backend Setup](../backend/backend-setup.md)
- [Frontend Setup](../frontend/frontend-setup.md)
- [Database Setup](../database/database-setup.md)
- [Common Setup Issues](../common-setup-issues.md)
