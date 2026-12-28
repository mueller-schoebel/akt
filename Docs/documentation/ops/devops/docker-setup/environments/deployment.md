# Deployment on Self-Hosted Server

> **Hinweis (Repo `mueller-schoebel/akt`):** Das Deploy wird im privaten Betriebsrepo ausgeführt (Übergangslösung `deploy-from-public`); dieses Repo enthält keinen Deploy-Workflow (nur `.github/deploy.yml.template`) und keinen Self-hosted-Runner. Beschriebene Deploy-Schritte laufen dort.

## 🚀 Deployment on Self-Hosted Server

### 1. GitHub Actions Workflow (`.github/deploy.yml.template`)

```yaml
jobs:
  deploy:
    runs-on: self-hosted
    steps:
      - uses: actions/checkout@v6
      - run: docker compose build
      - run: docker compose up -d
```

Runs automatically on push to `main` branch.

### 2. Runner Setup

See for:

- [Installation Guide](../../github-actions/installation.md) - Step-by-step runner setup
- Service Management - Docker permissions and systemd service
- [Docker Network Configuration](../../github-actions/docker-network.md) - Network setup

### 3. Production Deployment

For production, additional steps are required:

```yaml
# Example for production:
services:
  backend:
    # Production config
    environment:
      - FLASK_ENV=production
      - DEBUG=False
    # Secrets from GitHub Actions
```

See if available.
