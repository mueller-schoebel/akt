#!/usr/bin/env bash
# Static checks of the merged prod compose config (docker-compose.yml + docker-compose.prod.yml):
#   1. Only Caddy publishes host ports (80/443).
#   2. Caddy -> backend is deterministic on the private `edge` network (AT-152):
#      the Caddyfile's /api upstream is a backend alias that exists only on
#      `edge`, Caddy's fixed edge address lies inside the edge subnet, only
#      Caddy and the backend are on `edge`, and the backend's TRUSTED_PROXIES
#      is exactly that subnet.
#   3. The Caddyfile's two log redaction `fields` blocks (error log, access log) match, and every
#      site block imports the access log (#1070).
#   4. `caddy validate` passes with the pinned prod Caddy image (needs Docker, pulls the image).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export SITE_ADDRESS="${SITE_ADDRESS:-adv.example.test}" DOCKER_NETWORK="${DOCKER_NETWORK:-proxy-tier}" DOCKER_GID=999
# Dummy values for the required (`:?`) interpolations; never used to run anything.
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-ci-dummy-password}" VITE_API_BASE_URL="${VITE_API_BASE_URL:-https://adv.example.test}"
created=()
for f in Backend/.env Frontend/.env CustomerPWA/.env; do
  [ -e "$f" ] || { : > "$f"; created+=("$f"); }
done
trap 'rm -f ${created[@]+"${created[@]}"}' EXIT
config="$(docker compose -f docker-compose.yml -f docker-compose.prod.yml config --format json)"

published="$(printf '%s' "$config" | python3 -c '
import json, sys
cfg = json.load(sys.stdin)
for name, svc in cfg["services"].items():
    for p in svc.get("ports", []) or []:
        print(name, p.get("published"))
')"
echo "$published"
bad="$(echo "$published" | grep -vE '^caddy (80|443)$' | grep -v '^$' || true)"
if [ -n "$bad" ]; then echo "❌ Unexpected published ports:"; echo "$bad"; exit 1; fi
echo "✅ Only caddy publishes 80/443."

printf '%s' "$config" | python3 -c '
import ipaddress, json, re, sys

cfg = json.load(sys.stdin)
services = cfg["services"]
errors = []

subnets = [c["subnet"] for c in (cfg.get("networks", {}).get("edge", {}).get("ipam", {}) or {}).get("config", []) or []]
if len(subnets) != 1:
    sys.exit(f"❌ networks.edge needs exactly one ipam subnet, found {subnets}")
edge = ipaddress.ip_network(subnets[0])

on_edge = sorted(name for name, svc in services.items() if "edge" in (svc.get("networks") or {}))
if on_edge != ["backend", "caddy"]:
    errors.append(f"only caddy and backend may join edge, found {on_edge}")

caddy_ip = ((services["caddy"].get("networks") or {}).get("edge") or {}).get("ipv4_address")
if not caddy_ip or ipaddress.ip_address(caddy_ip) not in edge:
    errors.append(f"caddy edge ipv4_address {caddy_ip} is not inside {edge}")

backend = services["backend"]
trusted = [ipaddress.ip_network(e.strip(), strict=False) for e in str((backend.get("environment") or {}).get("TRUSTED_PROXIES", "")).split(",") if e.strip()]
if trusted != [edge]:
    errors.append(f"backend TRUSTED_PROXIES must be exactly the edge subnet {edge}, found {[str(t) for t in trusted]}")

edge_aliases = set(((backend.get("networks") or {}).get("edge") or {}).get("aliases") or [])
other_aliases = set()
for net, conf in (backend.get("networks") or {}).items():
    if net != "edge":
        other_aliases.update((conf or {}).get("aliases") or [])

caddyfile = open("Caddyfile", encoding="utf-8").read()
api_block = re.search(r"handle /api/\* \{(.*?)\n\t\}", caddyfile, re.S)
upstreams = re.findall(r"reverse_proxy\s+([\w.-]+):5000", api_block.group(1) if api_block else "")
if len(upstreams) != 1:
    errors.append(f"Caddyfile /api block needs exactly one backend reverse_proxy, found {upstreams}")
else:
    host = upstreams[0]
    if host not in edge_aliases or host in other_aliases or host in {"backend", backend.get("container_name")}:
        errors.append(f"Caddyfile /api upstream {host!r} must be a backend alias that exists only on edge (edge aliases: {sorted(edge_aliases)})")

if errors:
    print("❌ Caddy -> backend path is not pinned to the edge network:")
    for e in errors:
        print(f"   - {e}")
    sys.exit(1)
print(f"✅ Caddy ({caddy_ip}) reaches the backend only via edge alias {upstreams[0]!r}; TRUSTED_PROXIES={edge}.")
'

# Pull mode (#72): the three app services use the published images and are never built on the host.
images_config="$(IMAGE_TAG=0000000000000000000000000000000000000000 APP_VERSION=9.9.9 docker compose \
  -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.images.yml config --format json)"
printf '%s' "$images_config" | python3 -c '
import json, sys

services = json.load(sys.stdin)["services"]
for name in ("backend", "frontend", "customer-pwa"):
    svc = services[name]
    want = f"ghcr.io/mueller-schoebel/akt-{name}:" + "0" * 40
    if svc.get("image") != want or svc.get("build"):
        found, build = svc.get("image"), svc.get("build")
        sys.exit(f"❌ {name}: expected image {want} without build, found {found!r}, build {build!r}")
versions = services["backend"]["environment"]["APP_VERSION"], services["frontend"]["environment"]["VITE_APP_VERSION"]
if versions != ("9.9.9", "9.9.9"):
    sys.exit(f"❌ pull mode must set the display version at runtime, found {versions}")
print("✅ docker-compose.images.yml uses the published images with the runtime version.")
'

# 3. Log redaction (#1070): the global error log and the (access_log) snippet carry the same
#    `fields` block (a snippet cannot be imported into the global options). Both copies must match.
python3 -c '
import re, sys
text = open("Caddyfile", encoding="utf-8").read()
blocks = [
    "\n".join(s for s in (line.strip() for line in body.splitlines()) if s and not s.startswith("#"))
    for _, body in re.findall(r"\n(\t+)fields \{\n(.*?)\n\1\}", text, re.S)
]
if len(blocks) != 2 or blocks[0] != blocks[1] or "request>uri" not in blocks[0]:
    sys.exit(f"❌ Caddyfile needs exactly two identical log `fields` blocks (global log default, access_log), found {len(blocks)}")
print("✅ Caddy log redaction is identical for the error log and the access log.")

# Every site block (top-level, not the global options, not a snippet) imports the access log.
sites = re.findall(r"(?m)^(?![\s#(]|\{\s*$)([^\n]+?)\s*\{\n(.*?)^\}", text, re.S)
missing = [addr for addr, body in sites if not re.search(r"(?m)^\timport access_log\s*$", body)]
if not sites:
    sys.exit("❌ No site blocks found in the Caddyfile.")
if missing:
    sys.exit(f"❌ Caddyfile site blocks without `import access_log`: {missing}")
print(f"✅ All {len(sites)} Caddyfile site blocks import access_log.")
'

# 4. `caddy validate` with the image production runs (digest from the merged config), so a broken
#    Caddyfile fails here and not in production. No network; dummy site addresses.
caddy_image="$(printf '%s' "$config" | python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["caddy"]["image"])')"
if ! out="$(docker run --rm --network none -e SITE_ADDRESS -e LEGACY_ADDRESS=legacy.example.test \
    -v "$PWD/Caddyfile:/etc/caddy/Caddyfile:ro" "$caddy_image" \
    caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1)"; then
  echo "$out" | tail -n 5
  echo "❌ caddy validate failed ($caddy_image)."
  exit 1
fi
echo "✅ caddy validate passed ($caddy_image)."
