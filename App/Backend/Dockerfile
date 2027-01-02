# Backend Dockerfile for AdventskalenderTombola
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install build dependencies for bcrypt and friends.
# The --only-upgrade step pulls Debian security fixes for runtime libraries the
# base image may still ship unpatched (zlib1g: CVE-2026-85091, libzstd1: CVE-2026-124851). Targeted per
# package instead of `apt-get upgrade` (hadolint DL3005); the Frontend/PWA
# images do the equivalent with `apk upgrade`.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libffi-dev \
    libssl-dev \
    libpq-dev \
    && apt-get install -y --no-install-recommends --only-upgrade \
    zlib1g \
    libzstd1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Upgrade the base image's pip to a pinned release: Trivy scans pip's vendored
# libraries (pip/_vendor/*), and pip 26.3 vendors msgpack 1.2.4
# (CVE-2026-114613 fixed in 1.2.3) and urllib3 2.8.0.
RUN pip install --no-cache-dir pip==26.3

# Install Python dependencies first (hash-locked; compiled from requirements.in via `make lock`)
COPY requirements.txt ./
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

# Copy application source
COPY . .

EXPOSE 5000

# Gunicorn runtime defaults (override via Backend/.env)
ENV GUNICORN_BIND=0.0.0.0:5000 \
    GUNICORN_WORKERS=2 \
    GUNICORN_THREADS=4 \
    GUNICORN_TIMEOUT=60

# Instance data (donator logos, exports) lives on the backend_data volume
# (mounted at /data in docker-compose.yml) so it survives redeploys.
ENV INSTANCE_PATH=/data/instance

# No control socket: nobody uses gunicornc here, and its path (/root/.gunicorn) is read-only in the container.
CMD ["sh", "-c", "gunicorn --bind ${GUNICORN_BIND} --workers ${GUNICORN_WORKERS} --threads ${GUNICORN_THREADS} --timeout ${GUNICORN_TIMEOUT} --no-control-socket 'app:create_app()'"]
