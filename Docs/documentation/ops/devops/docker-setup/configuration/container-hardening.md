# Container Hardening and Image Updates

## Runtime restrictions

Every service in `App/docker-compose.yml` and `App/docker-compose.prod.yml` runs with:

- `read_only: true`: the root file system cannot be changed. Every path a service writes to is a volume or a `tmpfs`.
- `cap_drop: ALL`: no Linux capabilities, except the ones listed below.
- `no-new-privileges:true`: no process can gain privileges, for example through a setuid binary.

| Service                    | Capabilities                                    | Writable paths (`tmpfs`)                          | Volumes                          |
| -------------------------- | ----------------------------------------------- | ------------------------------------------------- | -------------------------------- |
| `db`                       | CHOWN, DAC_READ_SEARCH, SETGID, SETUID          | `/run/postgresql`, `/tmp`                         | data directory                   |
| `backend`                  | none                                            | `/tmp` (256 MB, uploads above 500 KB)             | `/data`, `/var/log/akt/client-ip` |
| `frontend`, `customer-pwa` | CHOWN, SETGID, SETUID                           | `/run`, `/var/cache/nginx`                        | none                             |
| `caddy` (production)       | none                                            | none                                              | `/data`, `/config`, `/var/log/caddy` |
| `vector` (production, optional) | none                                       | none                                              | `/var/lib/vector`, `/var/log/security-events`; no network |
| `clamav`                   | CHOWN, DAC_OVERRIDE, FOWNER, SETGID, SETUID     | `/run`, `/tmp`, `/var/log/clamav`                 | `/var/lib/clamav`                |
| `docker-proxy`             | none                                            | none                                              | none                             |

`db`, `clamav` and nginx start as root and then switch to their own user; the capabilities are for that step.
`App/scripts/check_prod_compose.sh` fails if a service lacks a restriction or has another capability.

Consequences:

- **Root in a container cannot bypass file modes** (except in `clamav`). Files that are copied into a volume by
  hand must be readable for the user of the service; files of `backend_data` belong to root. `deploy.sh release`
  makes `App/Caddyfile` readable for Caddy and `App/vector/vector.yaml` for the collector.
- **The frontend writes its runtime files to `/run/akt-web`** (`runtime-config.js` and `sw.js`), not next to the build.
- **`docker cp` into a container works only for volumes.** For `/tmp` use `docker exec -i <container> sh -c 'cat > /tmp/file'`.
- **`deploy.sh rollback` starts the previous images without `read_only`**, because they may be older than this
  setting. The next deploy turns it on again.

Check a running stack:

```bash
docker inspect -f '{{.Name}} ro={{.HostConfig.ReadonlyRootfs}} drop={{.HostConfig.CapDrop}} add={{.HostConfig.CapAdd}} {{.HostConfig.SecurityOpt}}' \
  $(docker ps -q --filter name=advent-)
```

If a service fails after an image update, look for `Read-only file system` or `Operation not permitted` in its
log. Add the one path as `tmpfs` or the one capability, in the compose file and in `check_prod_compose.sh`.
Check the ClamAV log too: its health check passes even when the signature update (`freshclam`) has failed.

## Image updates

| Image                                | Pinned by                       | Update                                                                     |
| ------------------------------------ | ------------------------------- | -------------------------------------------------------------------------- |
| `postgres` in `docker-compose.yml`   | patch version and digest        | monthly Dependabot PR; major versions are ignored                          |
| `vector` in `docker-compose.prod.yml` | version and digest             | monthly Dependabot PR; `security_log_test.sh` must pass                    |
| `caddy`, `docker-proxy`              | digest                          | by hand, for example after a finding in the weekly image scan              |
| `clamav`                             | floating tag `stable`           | `docker compose pull clamav`; the signatures update themselves every day   |
| base images of the three Dockerfiles | minor version                   | rebuilt with every release; monthly Dependabot PR                          |
| `postgres:16-alpine` in CI, `restore_test.sh` and `mirror_test_env.sh` | major version | none: throwaway databases, so CI tests a new patch version early |

Routine for a Postgres patch version, once a month or when a security release is out:

1. Merge the Dependabot PR into `dev`, or look up the digest with
   `docker buildx imagetools inspect postgres:16.<patch>-alpine` and change the tag and the digest together.
   Read the release notes: some patch versions ask for a `REINDEX`.
2. Deploy to the test environment. `deploy.sh` makes a backup first and then recreates `db`, which interrupts the
   database for a few seconds.
3. Check the log: `docker logs advent-db` must show the new version and `ready to accept connections`.
4. Release as usual. To go back, restore the old tag and digest; patch versions of one major use the same data directory.

A new major version cannot read the existing data directory. It needs a dump and restore and its own ticket.
