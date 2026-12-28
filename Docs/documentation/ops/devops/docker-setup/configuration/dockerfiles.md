# Dockerfile Details

## 🐳 Dockerfile Details

### Backend Dockerfile

```dockerfile
FROM python:3.13-slim
# Install build deps (bcrypt, libssl)
# COPY requirements.txt
# pip install -r requirements.txt
# COPY source code
EXPOSE 5000
CMD ["python", "app.py"]
```

- **Host:** `0.0.0.0` (all interfaces)
- **Port:** 5000
- **Volumes:** SQLite DB under `/data`

### Frontend Dockerfile

```dockerfile
FROM node:22-alpine
# npm ci (install dependencies)
# COPY source code
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host"]
```

- **Host:** `0.0.0.0` (all interfaces)
- **Port:** 5173
- **Dev Server:** Vite with Hot Module Replacement (HMR)

CI lints (hadolint), builds and scans (Trivy) all three Dockerfiles - see [Docker Image CI Checks and Scanning](../operations/image-scanning.md).
