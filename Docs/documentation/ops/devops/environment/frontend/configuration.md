# Frontend Environment Configuration

> [!NOTE]
> **AI TL;DR**
>
> - **Purpose**: Configure frontend API endpoints, timeouts, and application metadata for the Vite build system.
> - **Most Important Rule**: Frontend environment variables must be prefixed with `VITE_`. In the Docker image they are applied at container start, not at build time.
> - **Key Features**:
>   - `VITE_APP_VERSION` is dynamically injected from Git tags during the deploy pipeline and displayed in the header and branding.
>   - In production builds (`import.meta.env.PROD === true`), the user registration UI is automatically hidden.
> - **Key Files**: [App/Frontend/.env](../../../../../../App/Frontend/.env.example), [App/Frontend/src/shared/utils/index.ts](../../../../../../App/Frontend/src/shared/utils/index.ts), [App/Frontend/src/screens/AuthScreen/AuthScreen.tsx](../../../../../../App/Frontend/src/screens/AuthScreen/AuthScreen.tsx)

## Configuration File Location

Frontend environment variables are configured in `App/Frontend/.env`.

## Required Variables

```env
# API Configuration
VITE_API_BASE_URL=http://localhost:5000
VITE_API_TIMEOUT=10000

# Application Information
VITE_APP_NAME=AdventskalenderTombola
VITE_APP_VERSION=1.0.0
```

## Optional Variables

```env
# Usability tracking (Umami, admin app only). OFF unless all three are set in a production build.
VITE_ANALYTICS_ENABLED=false
VITE_ANALYTICS_WEBSITE_ID=
VITE_ANALYTICS_SCRIPT_URL=
```

With the flag off there is no script loading and no network call (also in dev and tests). Details, CSP and the
Umami runbook: [usability-tracking-frontend.md](../../../analytics/usability-tracking-frontend.md).

## Setup Instructions

```bash
cd App/Frontend
cp .env.example .env
# Edit .env if needed (usually OK for local development)
```

## Production Mode Behaviors

The frontend behaves differently depending on the build profile:

### Dynamic Version Injection

During the release-deploy pipeline ([deploy.yml](../../../../../../.github/deploy.yml.template)), the runner fetches all git tags, strips the leading `v`, and exports the value as `VITE_APP_VERSION`. This version is passed to the image build as its default (a `VITE_APP_VERSION` in the container environment overrides it) and displayed next to the app title in the main application header and the login branding screen.

### Registration Deactivation

When built for production (Vite sets `import.meta.env.PROD` to `true`):

- The registration tab is hidden and deactivated in [AuthScreen.tsx](../../../../../../App/Frontend/src/screens/AuthScreen/AuthScreen.tsx).
- Users can only log in; new user creation is locked in the UI.

## Accessing Variables in Code

Use `getEnvConfig()` from `@shared/utils` to read configurations:

```typescript
import { getEnvConfig } from '@shared/utils'

const { apiBaseUrl, appVersion } = getEnvConfig()
```

## Technical Details

- **Docker image (test, production):** the image is environment-neutral (#72). At container start
  `App/Frontend/nginx/40-runtime-config.sh` writes the known `VITE_*` values of the container environment to
  `/runtime-config.js`, which `index.html` loads before the bundle. Changing a value needs a new container, not a
  new image. The script has a fixed key list: add a new variable there, in `docker-compose.yml` and in `vite-env.d.ts`.
- **`npm run dev`, `vite preview`, E2E:** `/runtime-config.js` is empty and the `VITE_*` values of the build apply.
- Without `VITE_API_BASE_URL` the app calls the API on its own origin (outside dev).
- `App/scripts/check_image_neutral.sh` checks in CI that no environment value ends up in an image.
- Everything in `/runtime-config.js` is public.
- All variables exposed to the frontend must start with the `VITE_` prefix.
- **NEVER** place sensitive credentials or keys in frontend configurations.
