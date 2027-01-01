# Published Images and Pull Deploy

The images of backend, frontend and customer PWA are built once per commit on `main`, checked, and
published to GHCR. A deploy can pull them instead of building on the host (#72). Pulling is
**opt-in**: without `IMAGE_TAG` everything works as before.

## Publishing

Workflow: `.github/workflows/publish-images.yml`, one job per image.

- **Trigger:** only a push to `main`. It has no pull request, manual or `workflow_run` trigger, and
  `scripts/ci/check_workflow_hardening.py` fails if one is added or if another workflow may write packages.
- **Names:** `ghcr.io/mueller-schoebel/akt-backend`, `akt-frontend`, `akt-customer-pwa`.
- **Tag:** the full commit SHA. There is no `latest`. A re-run skips an image that already has its tag.
- **Order:** push without a tag, pull that digest, run `App/scripts/check_image_neutral.sh` and Trivy
  (vulnerabilities and secrets) on it, then tag the same digest. A failed check leaves no tag, so the
  image cannot be deployed. Its untagged digest stays in the registry.
- **Content:** no environment values, no `.env`, no tests, test data or developer requirements
  (`App/Backend/.dockerignore`), no [development-only dependency](image-scanning.md#development-only-dependencies). A package is public, so never add a secret to a build.

**Once, by a human:** GitHub creates a new package as private. After the first run, open each of the three
packages (organization page, *Packages*, *Package settings*, *Change visibility*) and set it to
**Public**. The organization must allow public packages (*Settings*, *Packages*). Until then a pull
without login fails, and the deploy stops before it changes anything.

## Deploying

`App/docker-compose.images.yml` replaces `build` by the published image. `deploy.sh` and
`compose_prod.sh` add it when `IMAGE_TAG` is set (Docker Compose >= 2.24).

| Variable      | Meaning                                                                                      |
| ------------- | -------------------------------------------------------------------------------------------- |
| `IMAGE_TAG`   | Full commit SHA. Must be the commit of the checkout, which provides compose and Caddy files. |
| `APP_VERSION` | Display version of backend and frontend. One image serves all environments, so it has none.   |

`deploy.sh pull` takes the place of `docker compose build`. It refuses anything but a full SHA, checks
that each image was built from that commit, and logs the digests. Compare them with the summary of the
publish run to prove that the checked image is the deployed one.

### Required change in the private deploy workflow

The deploy workflow is not in this repository. The names refer to `.github/deploy.yml.template`.
Until this change is made, deploys keep building on the host.

1. Add an opt-in switch, for example an environment variable `DEPLOY_PULL_IMAGES`. If it is `true`,
   set `IMAGE_TAG` after the checkout and before the first `deploy.sh` call:

   ```bash
   if [ "${DEPLOY_PULL_IMAGES:-}" = true ]; then
     IMAGE_TAG="$(git rev-parse HEAD)"
     export IMAGE_TAG
   fi
   ```

   `APP_VERSION` is already exported there.
2. Replace `$COMPOSE build`:

   ```bash
   if [ -n "${IMAGE_TAG:-}" ]; then "$DEPLOY" pull; else $COMPOSE build; fi
   ```

   `snapshot`, `backup`, `migrate`, `release` and `rollback` stay as they are.
3. Production, if `IMAGE_TAG` is set: also append `IMAGE_TAG` and `APP_VERSION` to `.env.prod`.
   `compose_prod.sh` reads them there. Without them, a later manual `up` would use a host build.
4. Kill switch of the admin service worker: every deploy rewrites `Frontend/.env`. Pass a variable
   `VITE_SW_KILL_SWITCH` and write it with the other values, otherwise the next deploy switches it off:

   ```bash
   printf 'VITE_SW_KILL_SWITCH=%s\n' "${VITE_SW_KILL_SWITCH:-}"
   ```

Only commits on `main` have images. For any other commit `pull` fails and names the missing tag; leave
the switch off to build that commit on the host.

## Rollback

- **Automatic or `deploy.sh rollback`:** `snapshot` tags the running images locally and saves their
  display versions. The rollback needs no registry and works from a pulled to a built image and back.
- **By tag, to any older published commit:** check out that commit on the host, then in `App/`
  (production; the env files of the last deploy must still be there):

  ```bash
  export IMAGE_TAG=<full commit SHA> APP_VERSION=<its version, for example 3.9.0>
  export COMPOSE=./scripts/ops/compose_prod.sh DEPLOY_ENV=production
  ./scripts/deploy/deploy.sh snapshot
  ./scripts/deploy/deploy.sh pull
  ./scripts/deploy/deploy.sh release
  ```

  Then set the same `IMAGE_TAG` and `APP_VERSION` in `.env.prod`. Otherwise the next manual
  `compose_prod.sh up` starts the newer images again. Starting the deploy workflow for the older
  commit does all of this, but also runs `migrate`, which fails if the database is on a newer revision.

The database is never rolled back, see
[Deploy hardening](../../github-actions/deploy-gate/deploy-hardening.md#rollback).

## Disk space

Pulled images keep their SHA tag, so `docker image prune` does not remove them. Remove old ones by tag
with `docker image rm`. Images in use by a container are refused.
