# Docker Network Configuration

> **Hinweis (Repo `mueller-schoebel/akt`):** In diesem öffentlichen Repo gibt es keinen Self-hosted-Runner; die CI läuft auf GitHub-gehosteten Runnern. Dieses Dokument beschreibt den Runner-Betrieb des früheren privaten Repos und gilt hier nur als Referenz.

Docker network setup for GitHub Actions runners and workflows.

## Docker Network for Runners

The AdventskalenderTombola project uses a `proxy-tier` Docker network for inter-container communication.

### Create Network

```bash
# Create the proxy-tier network
docker network create proxy-tier

# Verify it exists
docker network ls | grep proxy-tier
```

### Why This Network?

The `proxy-tier` network allows:

- Runner container to communicate with application services
- Database access from application
- Service-to-service communication
- Isolated networking from host machine

## Network in Workflows

Workflows reference the network in `.github/deploy.yml.template`:

```yaml
jobs:
  deploy:
    runs-on: self-hosted
    steps:
      - uses: actions/checkout@v4
      - name: Build and start services
        working-directory: App
        run: docker compose build && docker compose up -d
```

The `docker-compose.yml` file defines:

```yaml
services:
  backend:
    # ...
    networks:
      - proxy-tier

  frontend:
    # ...
    networks:
      - proxy-tier

networks:
  proxy-tier:
    external: true # Network must already exist
```

## Verify Network

```bash
# List networks and containers
docker network inspect proxy-tier

# You should see connected containers listed

# Test connectivity
docker run --rm --network proxy-tier alpine ping backend
```

## Multiple Networks

For multiple runners with different projects:

```bash
# Create separate networks
docker network create proxy-tier      # AdventskalenderTombola
docker network create other-network   # OtherProject
docker network create app-network     # AnotherProject
```

Update `docker-compose.yml` for each project:

```yaml
networks:
  app-network: # Custom network name
    external: true
```

## Network Troubleshooting

### Service Can't Connect

```bash
# Check if network exists
docker network ls

# Check if container is attached
docker network inspect proxy-tier

# Restart services if network changed
docker compose down
docker compose up -d
```

### Port Conflicts

If multiple runners use same ports, change in `docker-compose.yml`:

```yaml
# Project 1
services:
  backend:
    ports:
      - "5000:5000"  # External:Internal

# Project 2 (use different external port)
services:
  backend:
    ports:
      - "5001:5000"  # Maps 5001 → internal 5000
```

### Cleanup Old Networks

```bash
# List unused networks
docker network ls

# Remove unused network
docker network rm network-name

# Or remove all unused
docker network prune
```

## Related Documentation

- Audit Runner - Second runner on the home server, several runners on one host
- General Docker configuration
- [Troubleshooting](troubleshooting/README.md) - Common network issues
