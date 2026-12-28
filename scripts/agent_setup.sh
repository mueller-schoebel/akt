#!/usr/bin/env bash
# Prepare a git worktree for agent work (hooks, lint, type-check) without downloading anything:
# link node_modules and the backend venv of the MAIN checkout into this worktree and install
# the git hooks (.husky/_, which a fresh worktree lacks: git then skips every hook silently).
#   make agent-setup                 links (skips existing paths) and hooks
#   make agent-setup ARGS=--remove   remove the links again (run this before finishing); hooks stay
# Exit 3: the main checkout's node_modules is stale. Exit 4: hooks or backend venv are missing.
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

[ "${1:-}" != "--remove" ] || exit 0

status=0

# Git runs the hooks through .husky/_ of the current worktree. husky is already installed, never
# fetch it. Check the files afterwards: husky exits 0 even when it did nothing (HUSKY=0).
husky="$here/node_modules/.bin/husky"
[ -x "$husky" ] || husky="$main/node_modules/.bin/husky"
if [ -x "$husky" ] && (cd "$here" && "$husky") && [ -x "$here/.husky/_/pre-push" ] && [ -f "$here/.husky/_/h" ]; then
  echo "installed git hooks (.husky/_)"
else
  status=4
  cat >&2 <<'EOF'
ERROR: git hooks are not installed in this worktree, git would skip them silently.
Install the dependencies (make agent-run TARGET=custom ARGS="-- npm ci"), then rerun make agent-setup.
EOF
fi

# The pre-push hook runs the backend lint with this venv (the worktree's own or the linked one).
if [ -d "$here/App/Backend" ] && [ ! -x "$here/App/Backend/venv/bin/ruff" ] && [ ! -x "$here/App/Backend/venv/Scripts/ruff.exe" ]; then
  status=4
  cat >&2 <<'EOF'
ERROR: no usable backend venv (App/Backend/venv), the pre-push hook would fail on ruff.
Create one here with Python 3.13, as in CI (remove a broken App/Backend/venv first):
  uv venv --seed --python 3.13 App/Backend/venv && make -C App/Backend install-dev
Or a human creates it once in the main checkout; then rerun make agent-setup in each worktree.
EOF
fi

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
exit "$status"
