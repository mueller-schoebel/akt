# Recovery Procedures

> **Hinweis (Repo `mueller-schoebel/akt`):** In diesem öffentlichen Repo gibt es keinen Self-hosted-Runner; die CI läuft auf GitHub-gehosteten Runnern. Dieses Dokument beschreibt den Runner-Betrieb des früheren privaten Repos und gilt hier nur als Referenz.

Cleanup, reset, and recovery procedures for corrupted or stuck runner configurations.

## Reset Runner Configuration

If configuration is corrupted or you need to reconfigure:

```bash
cd ~/github-runner

# Backup current config
cp -r .runner .runner.backup
cp -r .credentials .credentials.backup

# Remove configuration
rm -f .runner
rm -f .credentials
```

## Reconfigure Runner

After backing up, reconfigure with new token:

```bash
cd ~/github-runner

./config.sh \
  --url https://github.com/mueller-schoebel/akt \
  --token <NEW_TOKEN> \
  --name <unique-name-here>

# Install service (if needed)
sudo ./svc.sh install

# Start service
sudo ./svc.sh start
```

## Full Service Restart

If you need to restart everything:

```bash
# Stop all runners
sudo ./svc.sh stop

# Stop Docker
sudo systemctl stop docker

# Restart Docker
sudo systemctl start docker

# Restart runners
sudo ./svc.sh start
```

## Nuclear Option: Clean Docker

⚠️ **Warning**: This removes ALL containers, images, and volumes. Use only as last resort.

```bash
cd ~/github-runner

# Stop everything
sudo ./svc.sh stop
sudo systemctl stop docker

# Clean Docker (removes all data!)
docker system prune -a --volumes

# Restart Docker
sudo systemctl start docker

# Restart runners
sudo ./svc.sh start
```

## Recover from Failed Cleanup

If cleanup left you in a bad state:

```bash
# Restore from backup
cd ~/github-runner
cp -r .runner.backup .runner
cp -r .credentials.backup .credentials

# Restart service
sudo systemctl restart actions.runner.<owner>-<repo>.*
```

## Related Documentation

For runner setup, see [Runner Issues](runner-issues.md).

For configuration issues, see [Docker Permissions](./docker/docker-permissions.md).

For general troubleshooting approach, see the [Troubleshooting Index](README.md).
