# Workflow Execution Issues

> **Hinweis (Repo `mueller-schoebel/akt`):** In diesem öffentlichen Repo gibt es keinen Self-hosted-Runner; die CI läuft auf GitHub-gehosteten Runnern. Dieses Dokument beschreibt den Runner-Betrieb des früheren privaten Repos und gilt hier nur als Referenz.

Troubleshooting for workflows that fail to run or complete.

## Workflow Fails to Run

### Step 1: Check Runner Logs During Execution

While workflow is running:

```bash
# View runner diagnostics in real-time
tail -f ~/github-runner/_diag/Runner_*.log

# Monitor service logs
sudo journalctl -u actions.runner.* -f

# Open in another terminal to see what happens
```

### Step 2: Check Runner Status

```bash
# Is runner available when workflow runs?
sudo systemctl status actions.runner.<owner>-<repo>.*

# List active workflows
docker ps

# Check if runner process is executing
ps aux | grep actions.runner
```

### Step 3: Verify Docker is Working

```bash
# Basic docker test
docker ps

# Test docker compose
docker compose version

# Check docker daemon
docker info

# All should return without errors
```

## Docker Access Issues in Workflows

If workflow fails with docker permission errors:

```bash
# Verify runner user can run docker
docker ps

# Test from runner's context
sudo -u runner docker ps

# If permission denied:
# See [Docker Permissions](docker-permissions.md)
```

## Verify Docker Compose Works

```bash
# In project directory
cd ~/github-runner/_work/AdventskalenderTombola/AdventskalenderTombola/App

# Test compose builds
docker compose build

# Test compose starts
docker compose up -d

# Check services running
docker ps

# Shutdown
docker compose down
```

## Workflow Runtime Errors

If workflow starts but fails:

### Check Application Logs

```bash
# View container logs
docker logs CONTAINER_NAME

# Follow logs in real-time
docker logs -f CONTAINER_NAME

# Access container shell
docker exec -it CONTAINER_NAME /bin/bash
```

### Common Workflow Failures

1. **Build fails**: Check Dockerfile, dependencies
2. **Port conflicts**: Another service using same port
3. **Network issues**: Containers can't communicate
4. **Resource limits**: Out of disk space, memory

### Debug Within Workflow

In `.github/deploy.yml.template`, add debug output:

```yaml
steps:
  - name: Check Docker
    run: |
      docker --version
      docker ps
      docker network ls

  - name: Build
    working-directory: App
    run: docker compose build

  - name: Start Services
    working-directory: App
    run: docker compose up -d

  - name: Check Services
    run: docker ps
```

## Workflow Times Out

If workflow runs too long:

```bash
# Check what's happening
sudo journalctl -u actions.runner.* -n 100 -f

# Monitor resource usage
docker stats

# Check CPU/memory
htop
```

Solutions:

- Increase timeout in workflow: `timeout-minutes: 60`
- Optimize builds (Docker layer caching)
- Increase server resources
- Run builds sequentially instead of parallel

## Enable Verbose Workflow Logging

In GitHub:

1. **Settings** → **Secrets and variables** → **Actions**
2. Add secret: `ACTIONS_STEP_DEBUG` = `true`
3. Re-run workflow

Or in workflow file:

```yaml
env:
  ACTIONS_STEP_DEBUG: true

jobs:
  deploy:
    runs-on: self-hosted
    steps:
      - uses: actions/checkout@v6
      # workflow continues...
```

This produces more detailed logs showing every command execution.
