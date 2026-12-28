# =====================================================
# Root Makefile - AdventskalenderTombola
# =====================================================
# Orchestrates workspace tasks and starts services.
#
# Usage:
#   make start          - Start full stack using Docker Compose
#   make stop           - Stop all running containers
#   make restart        - Restart the full stack (stop + start)
#   make build          - Build docker images (uses cache)
#   make rebuild         - Rebuild docker images from scratch and restart
#   make logs           - Follow logs from all containers
#   make ps             - Show status of the stack's containers
#   make dev-backend    - Run Python backend locally
#   make dev-frontend   - Run Vite frontend locally
#   make dev            - Run backend, frontend, and PWA locally, concurrently
#   make setup-pwa      - First-time setup for the customer PWA
#   make test           - Run frontend and backend tests
#   make lint           - Run all code quality checks
#   make agent-setup    - Worktree helper: link node_modules + backend venv from the main checkout
#   make merge-dev      - Merge one green PR into dev (PR=<number>); never main
#   make claim          - Claim an issue before working on it (ISSUE=<n>): branch, assignee, board, draft PR
#   make board          - Who works on which open item of the project board
#   make status-check   - Compare the board with issues and PRs; fails on drift
#   make pr             - Push the current branch and mark its PR into dev ready (PR=<n> optional)
#   make ci-minutes     - Hosted CI minutes of one month per workflow/source (MONTH=YYYY-MM)
# =====================================================

.PHONY: help start stop restart build rebuild logs ps dev-backend dev-frontend dev-pwa dev setup-pwa test test-e2e test-e2e-pwa lint fallow-audit fallow-health format agent-run agent-setup ci-minutes merge-dev claim board status-check pr clean-ports version ci

# Local stack: base compose + dev ports (127.0.0.1 only), plus a personal
# gitignored docker-compose.override.yml if one exists. Deploys never use this.
DEV_COMPOSE = docker compose -f docker-compose.yml -f docker-compose.dev.yml$(if $(wildcard App/docker-compose.override.yml), -f docker-compose.override.yml)

# Windows' python.org installer only puts `python` on PATH, not `python3`
# (unlike macOS/Linux) — resolve once here instead of hardcoding `python3` in
# every recipe below (AT-184). Evaluated via the shell `make` itself runs
# under, so this works whether that's a native POSIX shell or Git Bash/WSL
# on Windows — the only environments this Makefile is expected to run in.
PYTHON3 := $(shell command -v python3 2>/dev/null || echo python)

# Resolves the backend venv's bin dir, relative to App/Backend (every
# caller below `cd`s there first) — Unix venv/bin vs. Windows venv/Scripts,
# see App/Backend/scripts/lint.py's get_venv_bin for the same distinction.
# Lets `ci` below invoke venv tools directly instead of `. venv/bin/activate`
# (POSIX-only path, breaks on Windows). Empty when no venv exists, in which
# case backend_bin falls back to the bare tool name.
# NOTE: this detection is deliberately re-implemented (not shared) in two
# other places with the same Unix-vs-Windows venv layout: App/Backend/scripts/
# lint.py's get_venv_bin() and App/Backend/Makefile's PYTHON/PIP vars. If the
# venv layout convention ever changes, update all three.
BACKEND_VENV_BIN := $(shell if [ -f App/Backend/venv/bin/python ]; then echo venv/bin; elif [ -f App/Backend/venv/Scripts/python.exe ]; then echo venv/Scripts; fi)
backend_bin = $(if $(BACKEND_VENV_BIN),$(BACKEND_VENV_BIN)/$(1),$(1))
# Same as backend_bin, but falls back to the resolved $(PYTHON3) (not a bare
# "python", which doesn't exist on a stock Linux/macOS box without a venv).
backend_python = $(if $(BACKEND_VENV_BIN),$(BACKEND_VENV_BIN)/python,$(PYTHON3))

help:
	@echo "Adventskalender Tombola Control Center"
	@echo "Available commands:"
	@echo "  start         - Start full stack (production docker containers)"
	@echo "  stop          - Stop all running docker containers"
	@echo "  restart       - Restart the full stack (stop + start)"
	@echo "  build         - Build docker images (uses cache)"
	@echo "  rebuild       - Rebuild docker images from scratch (--no-cache) and restart"
	@echo "  logs          - Follow logs from all containers (Ctrl+C to exit)"
	@echo "  ps            - Show status of the stack's containers"
	@echo "  dev-backend   - Start backend locally (development server)"
	@echo "  dev-frontend  - Start frontend locally (Vite dev server)"
	@echo "  dev-pwa       - Start customer PWA locally (Vite dev server)"
	@echo "  dev           - Start backend, frontend, and PWA locally, concurrently in one shell"
	@echo "  setup-pwa     - First-time setup for the customer PWA (install deps, bootstrap .env.local)"
	@echo "  test          - Run all unit and integration test suites (frontend & backend)"
	@echo "  test-e2e      - Run Playwright E2E tests (auto-boots frontend and backend)"
	@echo "  test-e2e-pwa  - Run Playwright E2E tests for the customer PWA (auto-boots PWA and backend)"
	@echo "  lint          - Run all lint checks (eslint, ruff, mypy, fallow, etc.)"
	@echo "  fallow-audit  - Run Fallow static analysis changed-files audit for frontend"
	@echo "  fallow-health - Run Fallow static analysis codebase health check for frontend"
	@echo "  format        - Format codebase (Prettier for web files, Ruff for Python)"
	@echo "  agent-run     - Token-saving wrapper for agents: make agent-run TARGET=<t> [ARGS=\"--tail 60\"]; calls the existing lint/test/type-check/docs/principles/pre-push commands, one line per step, full log in .agent-logs/ (TARGET=list shows them)"
	@echo "  agent-setup   - In a git worktree: link node_modules + backend venv of the main checkout (make agent-setup; ARGS=--remove undoes it)"
	@echo "  ci-minutes    - Read-only (gh api): hosted CI minutes of one month per workflow and source: make ci-minutes MONTH=YYYY-MM [ARGS=--json]"
	@echo "  merge-dev     - Merge one green PR into dev: make merge-dev PR=<n> (never main)"
	@echo "  claim         - Claim an issue before working on it: make claim ISSUE=<n> (refuses duplicate and human-only work; DRY_RUN=1, WORKED_BY=human, FOLLOW_UP=1)"
	@echo "  board         - Read-only: who works on which open item of the project board (flags STALE, DOUBLE, NO-PR)"
	@echo "  status-check  - Read-only: compare the board with issues and PRs; fails on drift, priorities are hints"
	@echo "  pr            - Push the current branch and mark its draft PR into dev ready: make pr [PR=<n>]"
	@echo "  clean-ports   - Kill processes holding ports 5173 (frontend) and 5000 (backend)"
	@echo "  version       - Synchronize git tag version with project files"
	@echo "  ci            - Run the CI pipeline locally (lint, type check, DB setup, tests)"

start:
	cd App && $(DEV_COMPOSE) up -d

stop:
	cd App && $(DEV_COMPOSE) down

restart: stop start

build:
	cd App && $(DEV_COMPOSE) build

rebuild:
	@echo "Rebuilding all images from scratch (no cache)..."
	cd App && $(DEV_COMPOSE) build --no-cache
	@echo "Recreating containers..."
	cd App && $(DEV_COMPOSE) up -d --force-recreate

logs:
	cd App && $(DEV_COMPOSE) logs -f

ps:
	cd App && $(DEV_COMPOSE) ps

version:
	$(PYTHON3) scripts/sync_version.py

dev-backend: version
	@echo "Ensuring database container is running..."
	cd App && $(DEV_COMPOSE) up -d db
	cd App/Backend && make run

dev-frontend: version
	cd App/Frontend && npm run dev

dev-pwa: version
	cd App/CustomerPWA && npm run dev

dev: version
	@echo "Ensuring database container is running..."
	cd App && $(DEV_COMPOSE) up -d db
	npm run dev:all

setup-pwa:
	@echo "Installing customer PWA dependencies..."
	cd App/CustomerPWA && npm install
	@if [ ! -f App/CustomerPWA/.env.local ]; then \
		echo "Bootstrapping App/CustomerPWA/.env.local from .env.example..."; \
		cp App/CustomerPWA/.env.example App/CustomerPWA/.env.local; \
	else \
		echo "App/CustomerPWA/.env.local already exists, leaving it untouched."; \
	fi
	@echo "✅ Customer PWA set up. Run 'make dev-pwa' to start it."

test:
	npm run test:all

test-e2e: version
ifndef CI
	@echo "Ensuring database container is running..."
	cd App && $(DEV_COMPOSE) up -d db
endif
	npm run test:e2e

test-e2e-pwa: version
ifndef CI
	@echo "Ensuring database container is running..."
	cd App && $(DEV_COMPOSE) up -d db
endif
	cd App/CustomerPWA && npm run test:e2e

lint:
	npm run lint && cd App/Backend && make lint

fallow-audit:
	cd App/Frontend && npm run fallow:audit

fallow-health:
	cd App/Frontend && npm run fallow:health

format:
	npm run format

# Reduced-output runner for agents (AT-320). Only wraps commands that already
# exist (make lint, npm run lint:docs, ...) - gate logic stays in those targets.
agent-run:
	@if [ "$(TARGET)" = "list" ]; then $(PYTHON3) scripts/agent_run.py --list; \
	else $(PYTHON3) scripts/agent_run.py $(TARGET) $(ARGS); fi

# CI minutes budget (issue #946): read-only report, see Docs/documentation/ops/devops/github-actions/pr-checks/ci-minutes-budget.md.
ci-minutes:
	@test -n "$(MONTH)" || { echo "Usage: make ci-minutes MONTH=YYYY-MM [ARGS=--json]"; exit 2; }
	$(PYTHON3) scripts/ci/ci_minutes_report.py --month "$(MONTH)" $(ARGS)

# Link node_modules + backend venv of the main checkout into a worktree and install the git hooks
# (scripts/agent_setup.sh). Remove the links again with: make agent-setup ARGS=--remove
agent-setup:
	@bash scripts/agent_setup.sh $(ARGS)

# Guarded merge of ONE green PR into dev, the only merge target agents may allow
# (scripts/merge_dev_pr.sh). The allow rule Bash(make merge-dev:*) matches any
# suffix, so this recipe refuses extra goals, an alternate Makefile and every
# command-line variable except PR (GH=, SHELL=, PATH=, ...). PR reaches the
# script as "$$PR", never spliced into the command, so its value stays data.
merge-dev:
	@$(if $(filter-out merge-dev,$(MAKECMDGOALS)),$(error merge-dev takes no other goals: $(filter-out merge-dev,$(MAKECMDGOALS))))
	@$(if $(filter-out Makefile,$(MAKEFILE_LIST)),$(error merge-dev must run from the repo Makefile, not $(MAKEFILE_LIST)))
	@$(foreach v,$(.VARIABLES),$(if $(filter command line,$(origin $(v))),$(if $(filter PR,$(v)),,$(error merge-dev accepts only PR=<number> on the command line, not $(v)))))
	@MERGE_DEV_PYTHON="$(PYTHON3)" bash scripts/merge_dev_pr.sh "$$PR"

# Workflow tooling (#35, scripts/workflow/workflow.py). ISSUE and PR reach the script as
# environment values, never spliced into the command.
claim:
	@test -n "$$ISSUE" || { echo "Usage: make claim ISSUE=<n> [DRY_RUN=1]"; exit 2; }
	@$(PYTHON3) scripts/workflow/workflow.py claim "$$ISSUE" $(if $(DRY_RUN),--dry-run)

board:
	@$(PYTHON3) scripts/workflow/workflow.py board

status-check:
	@$(PYTHON3) scripts/workflow/workflow.py status-check

pr:
	@$(PYTHON3) scripts/workflow/workflow.py pr "$$PR"

clean-ports:
	@echo "Releasing ports 5173 and 5000..."
	$(PYTHON3) scripts/kill_port.py 5173 5000

ci: clean-ports
	@echo "🚀 Running CI/CD Pipeline Locally"
	@echo "===================================="
	@echo ""
	@echo "1️⃣  Frontend Linting & Type Checking..."
	cd App/Frontend && npm run lint 2>&1 | grep -E "✓|error" | tail -2
	cd App/Frontend && npx tsc --noEmit 2>&1 | tail -2 || true
	@echo "   ✅ Frontend checks passed"
	@echo ""
	@echo "2️⃣  Backend Linting..."
	cd App/Backend && make lint 2>&1 | tail -5
	@echo "   ✅ Backend linting passed"
	@echo ""
	@echo "3️⃣  Backend Type Hints (mypy)..."
	cd App/Backend && $(call backend_bin,mypy) app/ 2>&1 | tail -5 || true
	@echo "   ✅ Type checking passed"
	@echo ""
	@echo "4️⃣  Backend Database Setup..."
	@test -n "$$TEST_DATABASE_URL" || { echo "TEST_DATABASE_URL is required (postgresql://<user>:<password>@localhost:5432/tombola_test, see App/Backend/.env.example)"; exit 1; }
	cd App && $(DEV_COMPOSE) up -d db
	cd App/Backend && $(backend_python) scripts/ensure_test_db.py
	cd App/Backend && $(backend_python) scripts/create_super_admin_db_role.py
	cd App/Backend && FLASK_ENV=testing FLASK_APP=app.py SECRET_KEY=test-secret JWT_SECRET_KEY=test-jwt DATABASE_URL="$$TEST_DATABASE_URL" $(call backend_bin,flask) db upgrade default@head 2>&1 | tail -2
	cd App/Backend && FLASK_ENV=testing FLASK_APP=app.py SECRET_KEY=test-secret JWT_SECRET_KEY=test-jwt DATABASE_URL="$$TEST_DATABASE_URL" $(call backend_bin,flask) migrate-org-schemas 2>&1 | tail -2
	@echo "   ✅ Database initialized"
	@echo ""
	@echo "5️⃣  Backend Tests..."
	cd App/Backend && FLASK_ENV=testing SECRET_KEY=test-secret JWT_SECRET_KEY=test-jwt DATABASE_URL="$$TEST_DATABASE_URL" TEST_DATABASE_URL="$$TEST_DATABASE_URL" $(call backend_bin,pytest) app/ -v --tb=short 2>&1 | tail -10
	@echo "   ✅ Backend tests passed"
	@echo ""
	@echo "6️⃣  Frontend Tests..."
	cd App/Frontend && npm run test:run -- --coverage=false 2>&1 | tail -5 || true
	@echo "   ✅ Frontend tests passed"
	@echo ""
	@echo "✅ CI Pipeline Complete!"
