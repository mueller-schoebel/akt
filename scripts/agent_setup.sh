#!/usr/bin/env bash
# Prepare a git worktree for agent work (hooks, lint, type-check) without installing anything:
# link node_modules and the backend venv of the MAIN checkout into this worktree.
#   make agent-setup                 create the links (skips existing paths)
#   make agent-setup ARGS=--remove   remove the links again (run this before finishing)
# Not for tasks that change dependencies (package.json / lockfiles): there, remove the
# node_modules links and install for real: make agent-run TARGET=custom ARGS="-- npm ci".
# The links are read-only conveniences; never run `npm install` through a linked node_modules.
set -euo pipefail

here="$(git rev-parse --show-toplevel)"
main="$(git worktree list --porcelain | sed -n '1s/^worktree //p')"
[ -n "$main" ] || { echo "cannot determine the main checkout" >&2; exit 1; }
if [ "$here" = "$main" ]; then
  echo "this is the main checkout; nothing to do"
  exit 0
fi

# Drift guard (#1006): the main checkout's node_modules is only as fresh as its last `npm ci`.
# If it no longer matches this worktree's package-lock.json, linking it makes tests run
# against other dependency versions than CI (e.g. antd 6.6.5 instead of the pinned 6.7.1),
# which looks like a test failure on unchanged dev. Compare the installed versions of all
# packages present in both files (link entries and platform-only optionals are skipped).
node_drift() {
  local installed="$main/node_modules/.package-lock.json"
  [ -f "$installed" ] || return 1
  command -v node >/dev/null || { echo "warning: node not found, dependency drift not checked" >&2; return 1; }
  node -e '
    const lock = require(process.argv[1]).packages, inst = require(process.argv[2]).packages
    const diff = Object.keys(lock).filter((k) => k && inst[k] && !lock[k].link && !inst[k].link
      && lock[k].version !== inst[k].version)
    if (!diff.length) process.exit(1)
    console.error(`${diff.length} installed package(s) differ from package-lock.json, e.g.:`)
    for (const k of diff.slice(0, 10)) console.error(`  ${k}: installed ${inst[k].version}, lockfile ${lock[k].version}`)
  ' "$here/package-lock.json" "$installed"
}

drift=0
if [ "${1:-}" != "--remove" ] && node_drift; then drift=1; fi

paths=("node_modules" "App/Frontend/node_modules" "App/Backend/venv")
for rel in "${paths[@]}"; do
  src="$main/$rel"; dst="$here/$rel"
  if [ "${1:-}" = "--remove" ]; then
    if [ -L "$dst" ]; then rm "$dst" && echo "removed $rel"; fi
    continue
  fi
  if [ "$drift" = 1 ] && [[ "$rel" == *node_modules ]]; then
    echo "skip $rel (main checkout's node_modules is stale)"; continue
  fi
  if [ ! -e "$src" ]; then echo "skip $rel (missing in main checkout)"; continue; fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then echo "skip $rel (exists)"; continue; fi
  mkdir -p "$(dirname "$dst")"
  ln -s "$src" "$dst" && echo "linked $rel"
done

if [ "$drift" = 1 ]; then
  cat >&2 <<'EOF'
ERROR: node_modules of the main checkout does not match this worktree's package-lock.json,
so it was not linked (tests would run against other dependency versions than CI).
Fix either way:
  - in this worktree: make agent-run TARGET=custom ARGS="-- npm ci"
  - or (human, when no agent uses it) refresh the main checkout: npm ci there, then rerun make agent-setup
EOF
  exit 3
fi
