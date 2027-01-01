#!/bin/sh
# Writes the public runtime configuration of the admin frontend at container start (#72).
#
# The image carries no environment-specific value: the same image runs on test and production.
# The nginx base image runs every executable /docker-entrypoint.d/*.sh before nginx starts, and a
# failure here stops the start. The result is public, so only the keys below are ever written;
# never add a secret. Unset and empty values are left out (the app then uses its own default).
#
# Usage: 40-runtime-config.sh [html directory]
set -eu

HTML_DIR="${1:-/usr/share/nginx/html}"
KEYS="VITE_API_BASE_URL VITE_API_TIMEOUT VITE_APP_NAME VITE_APP_VERSION VITE_PRODUCTION_URL
VITE_ANALYTICS_ENABLED VITE_ANALYTICS_WEBSITE_ID VITE_ANALYTICS_SCRIPT_URL VITE_SW_KILL_SWITCH"

body=""
for key in $KEYS; do
  eval "value=\${$key:-}" # key comes from the fixed list above
  [ -n "$value" ] || continue
  case "$value" in
    *[[:cntrl:]]*)
      echo "runtime-config: ERROR $key contains a control character" >&2
      exit 1 ;;
  esac
  escaped="$(printf '%s' "$value" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' -e 's/</\\u003c/g')"
  body="$body${body:+,}\"$key\":\"$escaped\""
done
printf 'window.__RUNTIME_CONFIG__={%s};\n' "$body" > "$HTML_DIR/runtime-config.js"

# Kill switch of the service worker (AT-287): no rebuild needed, see admin-pwa.md.
if [ "${VITE_SW_KILL_SWITCH:-}" = true ]; then
  cp "$HTML_DIR/sw-kill.js" "$HTML_DIR/sw.js"
  echo "runtime-config: service worker kill switch is ON" >&2
fi
