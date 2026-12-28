# Docker Network Debugging

Troubleshooting Docker network issues and container connectivity problems.

## Verify Network Exists

```bash
# Check if proxy-tier network exists
docker network ls | grep proxy-tier

# If missing: create it
docker network create proxy-tier
```

## Check Network Connection Status

```bash
# List all networks
docker network ls

# Inspect proxy-tier network
docker network inspect proxy-tier

# Should show connected containers in output
```

## Test Container-to-Service Connectivity

### Quick Connectivity Check

```bash
# Start temporary container on network
docker run --rm --network proxy-tier alpine ping backend

# Should resolve and respond

# Test specific service
docker run --rm --network proxy-tier alpine ping postgres
```

### Full Service Resolution Test

```bash
# Test DNS resolution
docker run --rm --network proxy-tier alpine nslookup postgres

# Test HTTP connectivity
docker run --rm --network proxy-tier alpine wget -O- http://backend:5000/health

# Test database connectivity (set PGPASSWORD to POSTGRES_PASSWORD from App/.env first)
read -rs PGPASSWORD && export PGPASSWORD
docker run --rm --network proxy-tier --env PGPASSWORD \
  postgres psql -h postgres -U postgres -d tombola -c "SELECT 1"
```

## Common Network Issues

### "Container can't reach other services"

**Cause**: Container not on same network as services

**Solution**:

```bash
# Check container network
docker inspect <container-id> | grep NetworkMode

# Connect container to proxy-tier
docker network connect proxy-tier <container-id>
```

### "Unknown host" errors

**Cause**: DNS resolution failing

**Solution**:

```bash
# Verify DNS in container
docker run --rm --network proxy-tier alpine cat /etc/resolv.conf

# Test DNS
docker run --rm --network proxy-tier alpine nslookup backend
```

### Port Mapping vs Network Mode

- **Port mapping** (8000:5000): Exposes container port to host
- **Network connection** (--network proxy-tier): Allows container-to-container communication

Both may be needed depending on your setup.

## Debug Network Traffic

### Monitor Docker Network Changes

```bash
# Watch network events
docker events --filter type=network

# Or check network status periodically
watch docker network inspect proxy-tier
```

### Check Running Containers on Network

```bash
# List containers and their networks
docker ps --format "table {{.Names}}\t{{.Networks}}"

# Or inspect specific container
docker inspect <container-id> --format='{{ json .NetworkSettings.Networks }}'
```

## Related Documentation

For detailed network setup, see [Docker Network Configuration](../../docker-network.md).

For general troubleshooting, see [Workflow Execution](../workflow-execution.md).
