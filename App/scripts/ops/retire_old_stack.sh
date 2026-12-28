#!/usr/bin/env bash
# Run on the HOME SERVER at the cutover, after the old production stack has been stopped.
#
# The test deployment runs in its own compose project with its own volumes, but it reuses the fixed
# container names (advent-*). This removes the old stack's stopped containers so it can take them;
# the old stack's volumes and images are NOT touched, so a rollback stays possible.
#
# Usage: retire_old_stack.sh            list what would be removed (dry run)
#        retire_old_stack.sh --yes      remove the stopped containers
set -euo pipefail

# The container names are fixed in docker-compose.yml; RETIRE_NAMES exists for tests only.
read -ra NAMES <<< "${RETIRE_NAMES:-advent-frontend advent-customer-pwa advent-backend advent-docker-proxy advent-clamav advent-db}"
yes=0
[ "${1:-}" = "--yes" ] && yes=1

existing=()
for c in "${NAMES[@]}"; do
  docker inspect "$c" >/dev/null 2>&1 && existing+=("$c")
done
if [ "${#existing[@]}" -eq 0 ]; then
  echo "Nothing to do: no advent-* containers exist."
  exit 0
fi

running=()
for c in "${existing[@]}"; do
  [ "$(docker inspect -f '{{.State.Running}}' "$c")" = true ] && running+=("$c")
done
if [ "${#running[@]}" -gt 0 ]; then
  echo "❌ Still running: ${running[*]}. Stop the old stack completely first (docker stop ...)." >&2
  exit 1
fi

project="$(docker inspect -f '{{ index .Config.Labels "com.docker.compose.project" }}' "${existing[0]}")"
workdir="$(docker inspect -f '{{ index .Config.Labels "com.docker.compose.project.working_dir" }}' "${existing[0]}")"
echo "Old stack: compose project '${project:-?}' in ${workdir:-?}"
echo "Containers: ${existing[*]}"
echo "Volumes that stay: $(docker volume ls -q --filter "label=com.docker.compose.project=${project}" | tr '\n' ' ')"

if [ "$yes" -ne 1 ]; then
  echo "Dry run. Re-run with --yes to remove the containers."
  exit 0
fi
docker rm "${existing[@]}" >/dev/null
echo "✅ Containers removed. Rollback: stop the test stack, then in ${workdir:-<old checkout>}/ run: docker compose -p ${project:-app} up -d"
