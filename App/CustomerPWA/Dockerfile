# CustomerPWA Dockerfile for AdventskalenderTombola (production static build)
# Build context: repo root (to access the workspace root package-lock.json)
#
# Note on build-time env vars: unlike App/Frontend (which uses axios with a
# baked-in VITE_API_BASE_URL), CustomerPWA calls the backend via relative
# fetch('/api/...') paths (see src/services/*/*.ts) and has no
# import.meta.env.VITE_* usage in production code — only vite.config.ts's
# *dev server* reads VITE_DEV_* vars, which never apply to `vite build`.
# So there are intentionally no VITE_* ARG/ENV declarations here.
FROM node:24-alpine@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS build

WORKDIR /app

# Copy workspace root manifests (lockfile lives here in an npm workspaces setup)
COPY package.json package-lock.json ./
# Copy customer-pwa workspace package.json
COPY App/CustomerPWA/package.json ./App/CustomerPWA/package.json

# Install only the customer-pwa workspace dependencies
RUN npm ci --workspace=App/CustomerPWA --omit=dev=false

# Copy customer-pwa source files
COPY App/CustomerPWA/ ./App/CustomerPWA/

# Work inside the customer-pwa workspace from here on
WORKDIR /app/App/CustomerPWA

# Two tsc passes (app + service worker) before the vite build, per
# package.json's "build" script — unlike Frontend's single tsc pass.
RUN npm run build

FROM nginx:1.31-alpine AS runtime

# The nginx:1.27 base tag is no longer rebuilt; pull in fixed Alpine package
# versions so the CI Trivy scan (AT-245) stays green on HIGH/CRITICAL OS CVEs.
RUN apk upgrade --no-cache

COPY App/CustomerPWA/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/App/CustomerPWA/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
