#!/usr/bin/env bash
# Checks that a built image carries no environment-specific value (#72) and no development-only
# dependency (#179). The images are meant for a public registry, so everything that differs between
# test and production must be runtime config.
#
#   check_image_neutral.sh <service> <image> <canary> [<build stage image>]
#
# The build stage image (docker build --target build, same arguments) is required for the frontend and
# the customer PWA: the bundle is rebuilt there with source maps, which name the npm packages in it.
#
# Build the image with <canary> in the shell environment and in every App/*/.env first (see
# docker-checks.yml): any copy that reaches the image is a leak. For the frontend it also starts the
# same image with two environments and checks what a browser would load.
# Starts only its own, uniquely named containers without published ports, and removes them.
set -euo pipefail

service="${1:?service}" image="${2:?image}" canary="${3:?canary}"
build_image="${4:-}"
name="tombola-neutral-$$-${RANDOM}"
tmp="$(mktemp -d)"
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT
fail() { echo "❌ $service: $*" >&2; exit 1; }
dev_dependencies="$(dirname "${BASH_SOURCE[0]}")/../../scripts/ci/check_dev_dependencies.py"
if [ "$service" != backend ] && [ -z "$build_image" ]; then fail "the build stage image is missing"; fi

# 1. Config and history: ENV, labels, build args.
if { docker image inspect "$image"; docker history --no-trunc "$image"; } | grep -F -- "$canary"; then
  fail "the canary is in the image config or history"
fi

# 2. File system of the final image.
docker create --name "$name" "$image" >/dev/null
files="$(docker export "$name" | tar -t)"
if [ "$service" != backend ]; then docker cp -q "$name:/usr/share/nginx/html" "$tmp/html"; fi
docker rm -f "$name" >/dev/null
if grep -E '(^|/)\.env(\.[^/]*)?$' <<<"$files"; then fail "an env file is in the image"; fi
if [ "$service" = backend ] \
  && grep -E '^app/(.*(_tests?|_test_utils|_fixture|/conftest)\.py|scripts/testdata.*|requirements-(dev|semgrep).*)$' <<<"$files"; then
  fail "tests, test data or developer requirements are in the image"
fi
python3 "$dev_dependencies" image "$service" <<<"$files" || fail "a development-only dependency is in the image"
if [ "$service" != backend ]; then
  docker run --name "$name" --network none "$build_image" \
    npx --no-install vite build --sourcemap hidden --outDir /tmp/maps --emptyOutDir >"$tmp/build.log" 2>&1 \
    || { cat "$tmp/build.log" >&2; fail "the rebuild with source maps failed"; }
  docker cp -q "$name:/tmp/maps" "$tmp/maps"
  docker rm -f "$name" >/dev/null
  python3 "$dev_dependencies" bundle "$service" "$tmp/html" "$tmp/maps" \
    || fail "a development-only dependency is in the bundle"
fi
case "$service" in
  backend) dir=/app ;;
  *) dir=/usr/share/nginx/html ;;
esac
# grep: 0 = found, 1 = not found, anything else = the check itself did not work.
rc=0
docker run --rm --name "$name" --network none --entrypoint grep "$image" -rlF -- "$canary" "$dir" || rc=$?
[ "$rc" -eq 1 ] || fail "the canary is in $dir (or grep failed, exit $rc)"
echo "✅ $service: no canary and no env file in the image."

if [ "$service" = backend ]; then
  # .dockerignore leaves test helpers out: every module that is shipped must still import.
  docker run --rm --name "$name" --network none -e SECRET_KEY=check -e JWT_SECRET_KEY=check "$image" python -c '
import importlib, pkgutil
import app, scripts.seed
bad = []
for module in pkgutil.walk_packages(app.__path__, "app.", onerror=bad.append):
    try:
        importlib.import_module(module.name)
    except ModuleNotFoundError as error:
        bad.append(f"{module.name}: {error}")
if bad:
    raise SystemExit("\n".join(bad))
' || fail "a shipped module does not import"
  echo "✅ backend: no tests in the image, every shipped module imports."
fi

[ "$service" = frontend ] || exit 0

# 3. One image, two environments.
for url in https://one.example.test https://two.example.test; do
  docker run -d --name "$name" --network none -e VITE_API_BASE_URL="$url" "$image" >/dev/null
  out=""
  for _ in $(seq 1 30); do
    out="$(docker exec "$name" wget -q -S -O - http://127.0.0.1/runtime-config.js 2>&1)" && break
    sleep 0.5
  done
  docker rm -f "$name" >/dev/null
  grep -qF "\"VITE_API_BASE_URL\":\"$url\"" <<<"$out" || fail "runtime-config.js lacks $url, got: $out"
  grep -qi 'Cache-Control: no-cache' <<<"$out" || fail "runtime-config.js may be cached"
  grep -qi 'Content-Security-Policy:' <<<"$out" || fail "runtime-config.js lacks the security headers"
done
echo "✅ $service: the same image serves the configuration of its container."
