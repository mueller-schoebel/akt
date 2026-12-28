# Frontend Dockerfile for AdventskalenderTombola (production static build)
# Build context: repo root (to access the workspace root package-lock.json)
FROM node:22-alpine AS build

WORKDIR /app

# Copy workspace root manifests (lockfile lives here in an npm workspaces setup)
COPY package.json package-lock.json ./
# Copy frontend workspace package.json
COPY App/Frontend/package.json ./App/Frontend/package.json

# Install only the frontend workspace dependencies
RUN npm ci --workspace=App/Frontend --omit=dev=false

# Copy frontend source files
COPY App/Frontend/ ./App/Frontend/

# Work inside the frontend workspace from here on
WORKDIR /app/App/Frontend

# Build-time Vite variables (provided via docker compose build args).
# VITE_API_BASE_URL has no default: a production image must bake in the real
# API URL. The compose file and the deploy workflow always pass it; the RUN
# check below fails the build if it is empty (localhost is dev-only).
ARG VITE_API_BASE_URL
ARG VITE_API_TIMEOUT=10000
ARG VITE_APP_NAME=AdventskalenderTombola
ARG VITE_APP_VERSION=1.0.0
ARG VITE_PRODUCTION_URL=
# Usability tracking (AT-267): off unless all three are set and ENABLED=true
ARG VITE_ANALYTICS_ENABLED=false
ARG VITE_ANALYTICS_WEBSITE_ID=
ARG VITE_ANALYTICS_SCRIPT_URL=

RUN test -n "$VITE_API_BASE_URL" || { echo "VITE_API_BASE_URL build arg is required" >&2; exit 1; }

ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
ENV VITE_API_TIMEOUT=${VITE_API_TIMEOUT}
ENV VITE_APP_NAME=${VITE_APP_NAME}
ENV VITE_APP_VERSION=${VITE_APP_VERSION}
ENV VITE_PRODUCTION_URL=${VITE_PRODUCTION_URL}
ENV VITE_ANALYTICS_ENABLED=${VITE_ANALYTICS_ENABLED}
ENV VITE_ANALYTICS_WEBSITE_ID=${VITE_ANALYTICS_WEBSITE_ID}
ENV VITE_ANALYTICS_SCRIPT_URL=${VITE_ANALYTICS_SCRIPT_URL}

RUN npm run build

FROM nginx:1.31-alpine AS runtime

# The nginx:1.27 base tag is no longer rebuilt; pull in fixed Alpine package
# versions so the CI Trivy scan (AT-245) stays green on HIGH/CRITICAL OS CVEs.
RUN apk upgrade --no-cache

COPY App/Frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY App/Frontend/nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /app/App/Frontend/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
