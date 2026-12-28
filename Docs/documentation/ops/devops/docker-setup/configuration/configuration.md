# Environment Configuration

## 🔧 Environment Variables

### Backend Configuration (`.env`)

Backend configuration via `.env` – Most important settings:

```dotenv
FLASK_ENV=development
DATABASE_URL=sqlite:///adventskalender.db
SECRET_KEY=your-secret-key-here-change-in-production
JWT_SECRET_KEY=your-jwt-secret-key-here-change-in-production
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
ADMIN_PASSWORD=<choose-an-admin-password>
```

### Frontend Configuration (`.env`)

Frontend configuration via `.env`:

```dotenv
VITE_API_BASE_URL=http://localhost:5000
VITE_APP_NAME=AdventskalenderTombola
```

**Note:** In the Docker container, `VITE_API_BASE_URL=http://backend:5000` is automatically set by compose.
