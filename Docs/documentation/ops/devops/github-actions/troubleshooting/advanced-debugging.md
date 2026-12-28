# Advanced Debugging

> **Hinweis (Repo `mueller-schoebel/akt`):** In diesem öffentlichen Repo gibt es keinen Self-hosted-Runner; die CI läuft auf GitHub-gehosteten Runnern. Dieses Dokument beschreibt den Runner-Betrieb des früheren privaten Repos und gilt hier nur als Referenz.

Troubleshooting for multiple runners, port conflicts, resource contention, and advanced debugging techniques.

## Multiple Runner Issues

### Check All Services Running

```bash
# List all runner services
sudo systemctl list-units --type=service | grep actions.runner

# Status of each runner
sudo systemctl status actions.runner.<owner>-<repo>.*
sudo systemctl status actions.runner.<owner>-<other-repo>.*
```

### Runner Name Conflicts

If two runners have the same name:

```bash
# List runners in GitHub UI
# Settings → Actions → Runners → Look for duplicates

# Unconfigure and rename old runner
cd ~/github-runner
./config.sh --url https://github.com/mueller-schoebel/akt \
  --token TOKEN \
  --name unique-name-here
```

See Audit Runner for detailed setup.

## Port Conflicts

Check what's using ports:

```bash
# List all listening ports
lsof -i -P -n | grep LISTEN

# Alternative with netstat
sudo netstat -tulpn | grep LISTEN

# Kill process on specific port
sudo fuser -k 5000/tcp  # Example: port 5000
```

**Solutions:**

- Change ports in `docker-compose.yml` for conflicting services
- Use different ports for each project
- Check [Docker Network Configuration](../docker-network.md) for network setup

## Resource Contention

When multiple runners cause high CPU/memory usage:

```bash
# Monitor Docker resource usage
docker stats

# Monitor system-wide resources
htop

# Find heavy processes (by memory)
ps aux | sort -k4 -r | head -10

# Find heavy processes (by CPU)
ps aux | sort -k3 -r | head -10
```

**Solutions:**

- Stop one runner: `sudo ./svc.sh stop`
- Limit parallel workflows in GitHub
- Run on separate servers
- Increase server resources

## Enable Verbose Logging

### Debug Environment Variable

```bash
# Set debug mode for runner
export ACTIONS_STEP_DEBUG=true

# Restart service to apply
sudo systemctl restart actions.runner.<owner>-<repo>.*

# View logs with debug output
sudo journalctl -u actions.runner.* -f
```

### Collect Diagnostic Information

```bash
# Create diagnostic bundle
cd ~/github-runner
sudo mkdir -p _diag
tar -czf ~/runner-diag.tar.gz ~/github-runner/_diag/

# Check file size
ls -lh ~/runner-diag.tar.gz

# Share with support if needed
```

## Monitor Multiple Services

Real-time monitoring of all relevant services:

```bash
# Terminal 1: Runner service logs
sudo journalctl -u actions.runner.* -f

# Terminal 2: Docker daemon logs
sudo journalctl -u docker -f

# Terminal 3: System resources
watch -n 1 'docker stats --no-stream'

# Terminal 4: Container status
watch docker ps
```

## Verify GitHub Connectivity

```bash
# Resolve GitHub domain
nslookup github.com

# Test reachability
ping -c 3 github.com

# Check system DNS config
cat /etc/resolv.conf
```

## Next Steps

- **Network issues?** See [Docker Network Debugging](./docker/docker-network-debug.md)
- **Need to reset?** See [Recovery Procedures](recovery-procedures.md)
- **Still not working?** See [Troubleshooting Index](README.md) for systematic approach

## Related Documentation

- [Runner Issues](runner-issues.md) — Service problems
- [Docker Permissions](./docker/docker-permissions.md) — Configuration issues
- [Workflow Execution](workflow-execution.md) — Workflow failures
- [Installation Guide](../installation.md) — Initial setup
