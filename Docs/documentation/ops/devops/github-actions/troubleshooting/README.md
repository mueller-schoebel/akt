# GitHub Runner Troubleshooting

> **Hinweis (Repo `mueller-schoebel/akt`):** In diesem öffentlichen Repo gibt es keinen Self-hosted-Runner; die CI läuft auf GitHub-gehosteten Runnern. Dieses Dokument beschreibt den Runner-Betrieb des früheren privaten Repos und gilt hier nur als Referenz.

Quick reference guide for common GitHub Actions runner issues.

## Common Issues Index

| Issue                                | Likely Cause                           | Guide                                           |
| ------------------------------------ | -------------------------------------- | ----------------------------------------------- |
| Runner shows "offline"               | Service not running or disconnected    | [Runner Issues](runner-issues.md)               |
| `docker: permission denied`          | User not in docker group               | [Docker Permissions](./docker/docker-permissions.md)     |
| Configuration token expired          | Token generated >1 hour ago            | [Docker Permissions](./docker/docker-permissions.md)     |
| Workflow fails                       | Docker not accessible or misconfigured | [Workflow Execution](workflow-execution.md)     |
| Multiple runners conflict            | Service/port/network conflicts         | [Advanced Debugging](advanced-debugging.md)     |
| Container can't reach other services | Docker network misconfigured           | [Docker Network Debug](./docker/docker-network-debug.md) |
| Need to reset configuration          | Corrupted config or token expired      | [Recovery Procedures](recovery-procedures.md)   |

## Quick Diagnostic Checklist

```bash
# 1. Is runner service running?
sudo systemctl status actions.runner.<owner>-<repo>.*

# 2. Is runner online in GitHub?
# Settings → Actions → Runners → Look for "online" status

# 3. Can docker run commands?
docker ps

# 4. Does docker-compose work?
docker compose version

# 5. Does the proxy-tier network exist?
docker network ls | grep proxy-tier
```

## Troubleshooting Guides

### Runner & Service Issues

- [Runner Offline / Service Not Running](runner-issues.md)
- Check systemd status, view logs, verify process

### Docker & Permissions

- [Docker Permissions & Configuration](./docker/docker-permissions.md)
- Docker group setup, token expiration, reconfiguration

### Workflow Execution

- [Workflow Fails to Run](workflow-execution.md)
- Docker access, docker-compose verification, workflow monitoring

### Advanced Issues

- [Multiple Runners & Port Conflicts](advanced-debugging.md)
- Multiple runner conflicts, port issues, resource contention, verbose logging
- [Docker Network Debugging](./docker/docker-network-debug.md)
- Network connectivity, container resolution, network configuration

### Recovery & Cleanup

- [Recovery Procedures](recovery-procedures.md)
- Configuration reset, service restart, cleanup operations

## General Debugging Tips

1. **Always check service logs first**

   ```bash
   sudo journalctl -u actions.runner.* -n 50 -f
   ```

2. **Verify prerequisites**
   - Runner service running: `sudo systemctl status`
   - Docker installed: `docker --version`
   - User in docker group: `groups runner`
   - Network exists: `docker network ls`

3. **Clear and restart**

   ```bash
   sudo ./svc.sh stop
   sudo ./svc.sh start
   ```

4. **Still not working?**
   - Check related documentation:
     - [Installation Guide](../installation.md)
     - Service Management
     - [Docker Network Configuration](../docker-network.md)
