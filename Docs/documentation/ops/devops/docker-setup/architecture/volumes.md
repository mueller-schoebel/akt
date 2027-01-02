# Volumes & Persistence

## 📦 Volumes & Persistence

### `backend_data` Volume

Stores SQLite database:

```bash
# Location on host (Docker managed)
docker volume inspect app_backend_data

# Or: Check backend container directory
docker exec advent-backend ls -la /data
```

### `client_ip_logs` and `caddy_client_ip_logs` Volumes

Files with full client IPs, written and deleted (at most 7 days) by the backend and by Caddy
(production only). They must never be part of a backup. See
[Client IPs: where and how long](../operations/access-log.md#client-ips-where-and-how-long).

### `vector_data` Volume

Read positions of the optional [security event log](../../../security/monitoring/security-event-log.md); no log content.
