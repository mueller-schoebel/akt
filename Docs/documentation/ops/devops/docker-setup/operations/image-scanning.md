# Docker Image CI Checks and Scanning

Workflow: `.github/workflows/docker-checks.yml` (reusable, called by the `docker-checks` job in `tests.yml`). The job is part of the aggregate `CI Status Check` (`ci-status`) and therefore follows the same scope as the other test jobs: it runs on pull requests into `main` (and dependabot PRs into `dev`), not on regular feature PRs into `dev`.

The weekly scan of the registry images that production runs (`db`, `clamav`, `docker-proxy`, `caddy`) is not part of this workflow. It runs on the home server, reports counts only and has no gate: see image-scan.md (#1081).

Runtime restrictions of the containers and the routine for image updates: [Container Hardening and Image Updates](../configuration/container-hardening.md).

## What runs

| Job              | Check                                                                                                                                                                                                         |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `hadolint`       | Lints `App/Backend`, `App/Frontend` and `App/CustomerPWA` Dockerfiles with `.hadolint.yaml` (fails at `warning`).                                                                                             |
| `compose-config` | Requires Docker Compose >= 2.24 (`depends_on.required` needs 2.20, `!reset` in the prod override needs 2.24), validates `docker-compose.yml` and the prod override, runs `App/scripts/check_prod_compose.sh`. |
| `build-scan`     | `docker compose build` per service (backend, frontend, customer-pwa), `App/scripts/check_image_neutral.sh`, then a Trivy scan.                                                                                  |

The jobs create `Backend/.env`, `Frontend/.env` and `CustomerPWA/.env` files because the compose file marks them `required: true`; no secrets are used. In `build-scan` they hold a canary value: `check_image_neutral.sh` fails if it, or any env file, ends up in an image (#72), and starts the frontend image with two different configurations.

The published images are checked again after the push: see [Published Images](published-images.md).

## Development-only dependencies

A development-only dependency must not reach a server (#179). `scripts/ci/check_dev_dependencies.py` fails if one does:

| Mode     | Checks                                                                                                                                                                                              | Runs in                                                                    |
| -------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| `static` | `requirements.txt`, everything the npm `dependencies` of a workspace install, and CSS or asset imports from packages. A list of known tools also catches a tool that is moved to `dependencies`.      | `pr-dev-checks.yml` and `quick-checks` in `tests.yml` (incl. Dependabot)   |
| `image`  | Backend: every installed distribution is in `requirements.txt`. All images: no `node_modules`.                                                                                                       | `check_image_neutral.sh`                                                   |
| `bundle` | Frontend and customer PWA: every npm package in the JavaScript belongs to the `dependencies` of that workspace. The build stage rebuilds with source maps; each script must equal the shipped one.    | `check_image_neutral.sh`                                                   |

`check_image_neutral.sh` runs in `docker-checks.yml` (required for the release PR) and in `publish-images.yml` before the tag is set. The checks fail if they cannot decide, for example when a script has no source map.

Not covered: system packages of the images, and a new tool that is declared as a production dependency and is not in the list (`NPM_TOOLS`, `PYTHON_TOOLS`).

## Trivy severity threshold

- Fails on `HIGH` and `CRITICAL` findings that have a fix available (`ignore-unfixed: true`). Unfixed findings are not actionable and would keep CI permanently red; they are still visible by running Trivy without that flag.
- Only vulnerabilities are scanned (`scanners: vuln`).

## Exceptions (.trivyignore.yaml)

Accepted findings go into `.trivyignore.yaml` in the repo root. Each entry needs:

- `id` (CVE or GHSA), optionally `paths`
- `statement`: why it is acceptable and where it is tracked
- `expired_at`: date, at most 90 days ahead

Trivy stops honoring an entry after `expired_at`, so an expired exception makes the job fail again and forces a re-review. Do not add entries without an expiry date.

## Hadolint exceptions

`.hadolint.yaml` ignores `DL3008` (apt version pinning) with the reason documented in the file. Add new ignores only with a comment.

## Running locally

```bash
docker run --rm -i hadolint/hadolint hadolint --config /dev/null - < App/Backend/Dockerfile
cd App && docker compose config --quiet
docker compose build backend && trivy image --severity HIGH,CRITICAL --ignore-unfixed --ignorefile ../.trivyignore.yaml app-backend
```

Locally the image is named `<project>-<service>`; CI sets `COMPOSE_PROJECT_NAME=advent` (`advent-backend`).
