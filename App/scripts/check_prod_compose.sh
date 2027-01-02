#!/usr/bin/env bash
# Static checks of the merged prod compose config (docker-compose.yml + docker-compose.prod.yml):
#   1. Only Caddy publishes host ports (80/443).
#   2. Caddy -> backend is deterministic on the private `edge` network (AT-152):
#      the Caddyfile's /api upstream is a backend alias that exists only on
#      `edge`, Caddy's fixed edge address lies inside the edge subnet, only
#      Caddy and the backend are on `edge`, and the backend's TRUSTED_PROXIES
#      is exactly that subnet.
#   3. The Caddyfile's two log redaction `fields` blocks (stdout, client IP file) cut the URI the same
#      way, stdout masks the IP and has no request headers, and every site imports the access log (#1070).
#   4. `caddy validate` passes with the pinned prod Caddy image (needs Docker, pulls the image).
#   5. A running Caddy writes full client IPs only to the client IP file, and deletes old files by age.
#   6. Every service has a read-only root file system, no capabilities beyond the list below and no new
#      privileges, and the Postgres image is pinned to a patch version of major 16 (runs after check 1).
#   7. The security event collector (profile `security-log`) is off by default and has no network. All other
#      checks run with the profile on, so they cover it.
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
prod=(docker compose -f docker-compose.yml -f docker-compose.prod.yml)
default_services="$(COMPOSE_PROFILES='' "${prod[@]}" config --services)"
config="$("${prod[@]}" --profile security-log config --format json)"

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

# 7. Off by default, and no way out for a container that reads full client IPs.
if grep -qx vector <<<"$default_services"; then echo "❌ vector must only start with the profile security-log."; exit 1; fi
printf '%s' "$config" | python3 -c '
import json, sys

vector = json.load(sys.stdin)["services"]["vector"]
if vector.get("network_mode") != "none" or vector.get("networks"):
    sys.exit("❌ vector must have network_mode none")
writable = sorted(v["target"] for v in vector["volumes"] if not v.get("read_only"))
if writable != ["/var/lib/vector", "/var/log/security-events"]:
    sys.exit(f"❌ vector: unexpected writable mounts {writable}")
print("✅ vector is off by default, has no network and reads its sources read-only.")
'

# 6. Runtime restrictions. A capability that an image really needs is added here and in the compose file;
#    see Docs/documentation/ops/devops/docker-setup/configuration/container-hardening.md.
printf '%s' "$config" | python3 -c '
import json, re, sys

CAP_ADD = {
    "db": {"CHOWN", "DAC_READ_SEARCH", "SETGID", "SETUID"},
    "clamav": {"CHOWN", "DAC_OVERRIDE", "FOWNER", "SETGID", "SETUID"},
    "frontend": {"CHOWN", "SETGID", "SETUID"},
    "customer-pwa": {"CHOWN", "SETGID", "SETUID"},
}
services = json.load(sys.stdin)["services"]
errors = []
for name, svc in services.items():
    if svc.get("read_only") is not True:
        errors.append(f"{name}: read_only is not true")
    if svc.get("cap_drop") != ["ALL"]:
        errors.append(f"{name}: cap_drop is not ALL")
    if svc.get("security_opt") != ["no-new-privileges:true"]:
        errors.append(f"{name}: security_opt is not exactly no-new-privileges:true")
    if svc.get("privileged"):
        errors.append(f"{name}: privileged")
    if extra := sorted(set(svc.get("cap_add") or []) - CAP_ADD.get(name, set())):
        errors.append(f"{name}: unexpected cap_add {extra}")
if not re.fullmatch(r"postgres:16\.\d+-alpine@sha256:[0-9a-f]{64}", services["db"]["image"]):
    errors.append("db: image must be postgres:16.<patch>-alpine@sha256:<digest>")
if errors:
    sys.exit("❌ Container restrictions:\n" + "\n".join(f"   - {e}" for e in errors))
print(f"✅ All {len(services)} services are read-only, without extra capabilities or new privileges; Postgres is pinned.")
'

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

# 3. Log redaction (#1070): stdout and the client IP file need the same URI rules (a snippet cannot be
#    imported into the global options). stdout also masks the IP and drops all request headers.
python3 -c '
import re, sys
text = open("Caddyfile", encoding="utf-8").read()
STDOUT = {"request>remote_ip ip_mask 24 48", "request>client_ip ip_mask 24 48", "request>remote_port delete",
          "request>headers delete", "resp_headers delete"}
def uri_rules(block):
    start = next((i for i, s in enumerate(block) if s.startswith("request>uri")), None)
    return block[start:block.index("}", start) + 1] if start is not None else []
blocks = [
    [s for s in (line.strip() for line in body.splitlines()) if s and not s.startswith("#")]
    for _, body in re.findall(r"\n(\t+)fields \{\n(.*?)\n\1\}", text, re.S)
]
if len(blocks) != 2 or not uri_rules(blocks[0]) or uri_rules(blocks[0]) != uri_rules(blocks[1]):
    sys.exit(f"❌ Caddyfile needs two log `fields` blocks (stdout, client IP file) with the same request>uri rules, found {len(blocks)}")
if missing := sorted(STDOUT - set(blocks[0])):
    sys.exit(f"❌ Caddyfile stdout log lacks: {missing}")
print("✅ Caddy cuts the URI the same way in both logs; stdout masks the IP and has no request headers.")

# Every site block (top-level, not the global options, not a snippet) imports the access log.
# The snippet has the bare directive: a log with its own output would bypass the global loggers.
if not re.search(r"(?m)^\(access_log\) \{\n(?:\t.*\n)*?\tlog\n", text):
    sys.exit("❌ Caddyfile snippet (access_log) without a bare `log`.")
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

# 5. Same image and Caddyfile, really running (plain http, no network, own container): requests from
#    127.0.0.1 must show up as 127.0.0.0 in the container log and in full only in the client IP file.
#    One seeded file is just past the limit, one is younger.
stamp() { python3 -c 'import sys; from datetime import UTC, datetime, timedelta; print((datetime.now(UTC) - timedelta(hours=int(sys.argv[1]))).strftime("%Y-%m-%dT%H-%M-%S.000"))' "$1"; }
old="client-ip-$(stamp 145)-time.log.gz" young="client-ip-$(stamp 143)-time.log.gz"
caddy_id="$(docker run -d --network none -e SITE_ADDRESS=http://adv.example.test -e LEGACY_ADDRESS=http://legacy.example.test \
  -v "$PWD/Caddyfile:/etc/caddy/Caddyfile:ro" "$caddy_image" sh -c \
  "mkdir -p /var/log/caddy && touch /var/log/caddy/$old /var/log/caddy/$young && exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile")"
trap 'rm -f ${created[@]+"${created[@]}"}; docker rm -fv "$caddy_id" >/dev/null 2>&1 || true' EXIT
request() { docker exec "$caddy_id" wget -q -T 5 -O /dev/null --header "Host: $1" \
  --header "X-Client-Ip: 198.51.100.7" --header "X-Unknown-Probe: 198.51.100.7" -U ua-probe "http://127.0.0.1$2" 2>/dev/null || true; }
for _ in $(seq 20); do docker exec "$caddy_id" nc -z 127.0.0.1 80 2>/dev/null && break; sleep 0.5; done
request adv.example.test "/api/x?probe=1" # 502: there is no backend, so this also writes an error line
request legacy.example.test /legacy-probe
request unknown.example.test /unknown-probe
sleep 1
container_log="$(docker logs "$caddy_id" 2>&1)"
# Also the files this run rotated (at the full hour); not the seeded ones, which are empty and no gzip.
file_log="$(docker exec "$caddy_id" sh -c 'cd /var/log/caddy; cat ./*.log; for f in ./*.log.gz; do [ ! -s "$f" ] || gzip -cd "$f"; done')"
files="$(docker exec "$caddy_id" ls /var/log/caddy)"
fail() { echo "❌ $1"; exit 1; }
for path in '/api/x?REDACTED' /legacy-probe /unknown-probe; do
  grep -F "\"uri\":\"$path\"" <<<"$container_log" | grep -qF '"client_ip":"127.0.0.0"' || fail "container log has no masked access line for $path"
  grep -F "\"uri\":\"$path\"" <<<"$file_log" | grep -qF '"client_ip":"127.0.0.1"' || fail "client IP file has no line with the full address for $path"
done
grep -qF '"logger":"http.log.error' <<<"$file_log" || fail "client IP file has no error line"
! grep -qE '"(remote_ip|client_ip)":"127\.0\.0\.1"' <<<"$container_log" || fail "container log contains a full client IP"
! grep -qF 198.51.100.7 <<<"$container_log" || fail "container log contains an address from a request header"
[ "$(grep -cF '"user_agent":"ua-probe"' <<<"$container_log")" -ge 2 ] || fail "container log has no user agent for the two sites"
! grep -qxF "$old" <<<"$files" || fail "client IP file past the limit was not deleted"
grep -qxF "$young" <<<"$files" || fail "client IP file within the limit was deleted"
echo "✅ Full client IPs are only in the client IP file, which is deleted by age."
