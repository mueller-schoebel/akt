# Runner Issues & Service Status

> **Hinweis (Repo `mueller-schoebel/akt`):** In diesem öffentlichen Repo gibt es keinen Self-hosted-Runner; die CI läuft auf GitHub-gehosteten Runnern. Dieses Dokument beschreibt den Runner-Betrieb des früheren privaten Repos und gilt hier nur als Referenz.

Troubleshooting for runner offline status and service problems.

## Runner Shows "Offline"

### Step 1: Check Service Status

```bash
# Check if service is running
sudo systemctl status actions.runner.<owner>-<repo>.*

# Output should show "active (running)"
```

If not running, restart:

```bash
cd ~/github-runner
sudo ./svc.sh stop
sudo ./svc.sh start

# Verify restart
sudo systemctl status actions.runner.<owner>-<repo>.*
```

### Step 2: View Service Logs

```bash
# Real-time logs (last 50 lines)
sudo journalctl -u actions.runner.<owner>-<repo>.* -n 50 -f

# Look for:
# - Connection errors
# - Authentication failures
# - Startup errors
```

### Step 3: Check Network Connectivity

```bash
# Verify GitHub API is reachable
curl -I https://github.com/api/v3

# Verify general connectivity
curl -I https://github.com/

# Both should return "HTTP/2 200" or similar
```

If network is blocked:

- Check server firewall rules
- Check ISP/network restrictions
- Verify DNS resolution: `ping github.com`

### Step 4: Check Runner Process

```bash
# Find runner process
ps aux | grep actions.runner

# Should show active processes running
# If no output: service not actually running
```

### Step 5: Verify in GitHub UI

In GitHub web interface:

1. Go to **Settings** → **Actions** → **Runners**
2. Look for your runner name
3. Status should show **online** (not offline)
4. Last activity timestamp should update

If still offline after restart:

- Check logs more carefully
- May need to regenerate configuration token (see [Docker Permissions](./docker/docker-permissions.md))

## Service Won't Start

If `sudo ./svc.sh start` fails:

```bash
# Check logs for startup error
sudo journalctl -u actions.runner.* -n 100 -f

# Check if another service with same name exists
sudo systemctl list-units --type=service | grep actions.runner

# If duplicates: uninstall and reinstall
cd ~/github-runner
sudo ./svc.sh uninstall
sudo ./svc.sh install
sudo ./svc.sh start
```

## Port or Permission Errors

```bash
# If permission denied starting service
sudo systemctl status actions.runner.* -l

# Check runner directory permissions
ls -la ~/github-runner/

# Should be owned by runner or your user
```

If permissions wrong:

```bash
# Fix ownership (if runner user exists)
sudo chown -R runner:runner ~/github-runner/

# Or to your current user
sudo chown -R $(whoami):$(whoami) ~/github-runner/

# Restart service
sudo ./svc.sh stop
sudo ./svc.sh start
```
