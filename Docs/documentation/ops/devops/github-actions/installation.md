# GitHub Runner Installation Guide

> **Hinweis (Repo `mueller-schoebel/akt`):** In diesem öffentlichen Repo gibt es keinen Self-hosted-Runner; die CI läuft auf GitHub-gehosteten Runnern. Dieses Dokument beschreibt den Runner-Betrieb des früheren privaten Repos und gilt hier nur als Referenz.

Step-by-step instructions for installing a GitHub Actions self-hosted runner.

> This guide covers the deploy runners (labels `test`, `prod`). The audit runner (label
> `audit`, #933) is installed by a script instead: see Audit Runner. Never
> run audits or PR code on the prod runner.

## Step 1: Connect to Server via SSH

```bash
ssh user@your-server.de
```

Replace `user` and `your-server.de` with your actual credentials.

## Step 2: Obtain Configuration Token

From your GitHub repository:

1. Go to **Settings** → **Actions** → **Runners**
2. Click **New self-hosted runner**
3. Select **Linux** and **x64**
4. Copy the displayed **Configuration Token** (valid for 1 hour)

Keep this token ready - you'll need it in the next step.

## Step 3: Create Runner Directory and Configure

On your server:

```bash
# Create directory for runner
mkdir -p ~/github-runner
cd ~/github-runner

# Download the latest runner (check releases for version)
curl -o actions-runner-linux-x64-2.318.0.tar.gz -L \
  https://github.com/actions/runner/releases/download/v2.318.0/actions-runner-linux-x64-2.318.0.tar.gz

# Extract
tar xzf ./actions-runner-linux-x64-2.318.0.tar.gz

# Configure runner with your token
./config.sh --url https://github.com/mueller-schoebel/akt --token YOUR_TOKEN_HERE
```

When prompted:

- **Runner name**: Enter a descriptive name (e.g., "docker-server-01")
- **Runner group**: Leave blank, press Enter
- **Working directory**: Use default `_work`, press Enter

## Step 4: Verify Configuration

The configuration script creates necessary files:

```bash
# Check configuration was successful
ls -la ~/github-runner/

# You should see:
# - .runner
# - .credentials
# - externalsteps/
# - actions-runner/
# - And other runner files
```

## Next Steps

Once configuration is complete, proceed to Service Management to run the runner as a persistent service.

## Troubleshooting

### Token Expired

If your token expired, generate a new one and reconfigure:

```bash
cd ~/github-runner
./config.sh --url https://github.com/mueller-schoebel/akt --token NEW_TOKEN_HERE
```

### Configuration Failed

Check that:

- You have internet connectivity
- Git is installed
- The token is correct and not expired
- You have write permissions in the directory
