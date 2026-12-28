# Docker Permissions & Configuration

> **Hinweis (Repo `mueller-schoebel/akt`):** In diesem öffentlichen Repo gibt es keinen Self-hosted-Runner; die CI läuft auf GitHub-gehosteten Runnern. Dieses Dokument beschreibt den Runner-Betrieb des früheren privaten Repos und gilt hier nur als Referenz.

Troubleshooting Docker access and configuration token issues.

## Docker Permission Denied Error

When you see: `docker: permission denied while trying to connect to the Docker daemon`

### Step 1: Verify User is in Docker Group

```bash
# Check if runner user is in docker group
groups runner

# Output should include "docker"
# Example: runner : runner docker
```

If docker group is missing:

```bash
# Add runner user to docker group
sudo usermod -aG docker runner

# If using different user:
sudo usermod -aG docker $(whoami)

# Verify change
groups runner
```

### Step 2: Apply Changes

```bash
# Refresh group membership
sudo systemctl restart actions.runner.<owner>-<repo>.*

# Or logout/login for current user
newgrp docker
```

### Step 3: Test Docker Access

```bash
# Test docker works
docker ps

# Should list containers without error
# If still permission denied: check group membership again

# Test docker compose
docker compose version
```

## Configuration Token Expired

When reconfiguring fails with token error:

### Step 1: Generate New Token

In GitHub:

1. Go to **Settings** → **Actions** → **Runners**
2. Click **New self-hosted runner** (or find your runner and click configure)
3. Copy the new **Configuration Token**

Token is valid for **1 hour only**.

### Step 2: Reconfigure Runner

```bash
cd ~/github-runner

# Reconfigure with new token
./config.sh --url https://github.com/mueller-schoebel/akt --token NEW_TOKEN_HERE
```

When prompted:

- **Runner name**: Use same name as before (or different if updating)
- **Group**: Leave blank
- **Work directory**: Keep default `_work`
- **Replace existing configuration**: Answer `Y` if prompted

### Step 3: Restart Service

```bash
# Restart with new config
sudo ./svc.sh stop
sudo ./svc.sh start

# Verify it's online
sudo systemctl status actions.runner.<owner>-<repo>.*
```

## Docker Socket Permissions

If docker group setup doesn't fix permissions:

```bash
# Check docker socket
ls -la /var/run/docker.sock

# Should be:
# srw-rw---- root docker /var/run/docker.sock
```

If permissions wrong:

```bash
# Restart docker to fix
sudo systemctl restart docker

# Or manually fix permission
sudo chmod 666 /var/run/docker.sock
```

Then restart runner service:

```bash
sudo ./svc.sh stop
sudo ./svc.sh start
```

## Still Can't Access Docker

```bash
# Verify docker is installed
docker --version

# Verify docker daemon is running
sudo systemctl status docker

# If not running:
sudo systemctl start docker
sudo systemctl enable docker

# Check docker info
docker info
```

If nothing works:

- Reinstall Docker: `sudo apt-get install docker.io`
- Ensure Linux user has been added to docker group
- Reboot server for group changes to take effect
