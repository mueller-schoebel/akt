# Frontend Dockerfile for AdventskalenderTombola (production static build)
# Build context: repo root (to access the workspace root package-lock.json)
FROM node:24-alpine@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS build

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

# No environment-specific build variables (#72): API URL, analytics etc. come from the container
# environment at start (nginx/40-runtime-config.sh), so one image runs on test and production.
# The version is only a default; a VITE_APP_VERSION in the container environment overrides it.
ARG VITE_APP_VERSION=1.0.0
ENV VITE_APP_VERSION=${VITE_APP_VERSION}

RUN npm run build

FROM nginx:1.31-alpine AS runtime

# The nginx:1.27 base tag is no longer rebuilt; pull in fixed Alpine package
# versions so the CI Trivy scan (AT-245) stays green on HIGH/CRITICAL OS CVEs.
RUN apk upgrade --no-cache

COPY App/Frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY App/Frontend/nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY App/Frontend/nginx/40-runtime-config.sh /docker-entrypoint.d/40-runtime-config.sh
COPY --from=build /app/App/Frontend/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
