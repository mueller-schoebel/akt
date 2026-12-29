# Rollout and Rollback of the Log Configuration

Belongs to [Caddy Access Log, Client IP Files and Docker Log Rotation](../operations/access-log.md).

- **First rollout of the client IP files:** the new volumes and the new variable change the config of
  `caddy` and `backend`, so the deploy recreates both and Docker deletes their old logs with full IPs.
  Check afterwards that no stopped old container is left (`docker ps -a`); its log would stay.
- **Rollback to a version before the client IP files:** the old version writes full IPs to stdout again,
  and nothing deletes the files any more. The volumes stay mounted, because the compose files are not
  rolled back. Delete the files by hand, at the latest 6 days after the rollback:

  ```bash
  docker exec advent-caddy sh -c 'rm -f /var/log/caddy/client-ip*'   # production only
  docker exec advent-backend sh -c 'rm -f /var/log/akt/client-ip/client-ip-*.jsonl'
  ```

  If the compose files were rolled back too, remove the volumes instead. Look at the names first; never
  use `docker compose down -v`, which would also delete the database:

  ```bash
  docker volume ls --filter name=client_ip_logs
  docker volume rm <project>_client_ip_logs <project>_caddy_client_ip_logs
  ```

  After a new rollout of the current version, check with the command under
  [Reading on the host](../operations/access-log.md#reading-on-the-host) that old files are gone and that no old container is left.
- **First rollout of #1070:** the `logging` block changes the config hash of every service. The
  deploy therefore recreates **all** containers, including db, clamav and docker-proxy, and their
  previous logs are lost. Deploy outside the December peak. `deploy.sh migrate` waits for db to be
  healthy (`up --wait`) before the migration starts. clamav is not awaited, because the migration
  does not need it and its healthcheck can take minutes.
- **Caddyfile changes:** the Caddyfile is a single-file bind mount. Compose does not recreate Caddy
  when only the file changes, and a checkout that replaces the file leaves the container on the old
  inode, so `caddy reload` would read the old content. `deploy.sh release` therefore compares the
  file's SHA-256 inside the container with the checkout and recreates Caddy if they differ (a few
  seconds without the edge).
- **Rollback:** `deploy.sh release` probes the site through Caddy and TLS, and the rollback restores
  the previous Caddyfile (#91, see
  [deploy hardening](../../github-actions/deploy-gate/deploy-hardening.md#rollback)). Compose files
  are not rolled back; by hand: check out the previous files, then
  `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --force-recreate caddy`.
