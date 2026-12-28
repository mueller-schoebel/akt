# =====================================================
# Backend Makefile - AdventskalenderTombola
# =====================================================
# Bundle of common backend tasks and scripts.
# Similar to package.json scripts but for Python backend.
#
# Usage:
#   make <target>
#   make help  # Show available targets
# =====================================================

.PHONY: help lint lint-files lint-ruff lint-mypy lint-bandit lint-docs lint-pyright lint-semgrep db-index-baseline lint-fix test test-quick check-lines clean install-dev lock run start format

# Use the virtualenv's Python when present (local dev) — Unix venv/bin vs.
# Windows venv/Scripts (AT-184; see scripts/lint.py's get_venv_bin for the
# same distinction). CI installs dependencies directly into the runner's
# Python without creating a venv, so fall back to that.
ifneq (,$(wildcard venv/bin/python))
PYTHON = venv/bin/python
PIP = venv/bin/pip
else ifneq (,$(wildcard venv/Scripts/python.exe))
PYTHON = venv/Scripts/python
PIP = venv/Scripts/pip
else
PYTHON = python3
PIP = pip3
endif

# Default target
help:
	@echo "Available targets:"
	@echo "  run           - Start the backend application"
	@echo "  start         - Alias for run"
	@echo "  format        - Format Python files (Ruff)"
	@echo "  lint          - Run all linters (file lengths, ruff, mypy, bandit, pydocstyle)"
	@echo "  lint-files    - Check file line limits (max 200 lines)"
	@echo "  lint-ruff     - Run ruff (code style & import sorting)"
	@echo "  lint-mypy     - Run mypy (type hints checking)"
	@echo "  lint-bandit   - Run bandit (security checks)"
	@echo "  lint-docs     - Run pydocstyle (docstring enforcement)"
	@echo "  lint-pyright  - Run pyright (report-only, non-blocking; see AT-187)"
	@echo "  lint-semgrep  - Run semgrep tenant-isolation rules + ratchet (AT-351; SEMGREP=command or absolute path)"
	@echo "  db-index-baseline - Write .ratchets/db-index-baseline.json from DATABASE_URL (AT-318; DB migrated to head; shrink-only)"
	@echo "  lint-fix      - Auto-fix linting issues (ruff --fix && ruff format)"
	@echo "  test          - Run tests with coverage"
	@echo "  test-quick    - Run tests without coverage"
	@echo "  check-lines   - Check file line limits"
	@echo "  install-dev   - Install development dependencies"
	@echo "  lock          - Re-compile hash-locked requirements*.txt from *.in (uv; UPGRADE=1 refreshes pins)"
	@echo "  clean         - Clean up cache and build files"
	@echo "  help          - Show this help message"

# Linting targets
lint:
	@echo "Running all linters..."
	$(PYTHON) scripts/lint.py
	$(PYTHON) scripts/check_project_structure.py
	$(PYTHON) scripts/check_architecture_boundaries.py

lint-files:
	@echo "Checking file line limits..."
	$(PYTHON) scripts/lint.py files

lint-ruff:
	@echo "Running ruff (code style & imports)..."
	$(PYTHON) scripts/lint.py ruff

lint-mypy:
	@echo "Running mypy (type hints)..."
	$(PYTHON) scripts/lint.py mypy

lint-bandit:
	@echo "Running bandit (security)..."
	$(PYTHON) scripts/lint.py bandit

lint-docs:
	@echo "Running pydocstyle (docstring enforcement)..."
	$(PYTHON) scripts/lint.py docs

lint-pyright:
	@echo "Running pyright (report-only — basic mode, non-blocking; see AT-187)..."
	$(PYTHON) -m pyright app/ || true

# AT-351: rule self-tests, then the scan; the ratchet (not semgrep's exit code)
# gates the finding count. Semgrep comes from requirements-semgrep.txt in its own
# venv (see Docs/documentation/ops/security/security-practices/security-scanning.md).
SEMGREP ?= semgrep
SEMGREP_JSON ?= semgrep-tenant.json
lint-semgrep:
	@echo "Running semgrep tenant-isolation rules..."
	cd ../../.semgrep && $(SEMGREP) --test --metrics=off --disable-version-check .
	$(SEMGREP) scan --metrics=off --disable-version-check --config ../../.semgrep/ --exclude='*_test.py' --exclude=conftest.py --text --json-output=$(SEMGREP_JSON) app
	$(PYTHON) ../../scripts/ci/ratchet.py check --only semgrep_tenant_findings --semgrep-json $(SEMGREP_JSON)

# AT-318: DB-index gap baseline. Needs DATABASE_URL pointing at a database migrated
# to head with at least one org schema (the same state migration-checks.yml builds).
# Writes only the gaps that still exist; new gaps must be fixed with an index.
db-index-baseline:
	@echo "Writing .ratchets/db-index-baseline.json from DATABASE_URL..."
	$(PYTHON) scripts/check_db_indexes.py --write-baseline

lint-fix:
	@echo "Auto-fixing linting issues..."
	ruff check --fix app/
	ruff format app/

# Testing targets
test:
	@echo "Running tests with coverage..."
	$(PYTHON) scripts/run_tests.py --coverage

test-quick:
	@echo "Running tests (quick mode)..."
	$(PYTHON) scripts/run_tests.py --quick

# File checking
check-lines:
	@echo "Checking file line limits..."
	$(PYTHON) scripts/check_file_lengths.py

# Development setup
install-dev:
	@echo "Installing development dependencies..."
	$(PIP) install --require-hashes -r requirements-dev.txt

# Re-compile the hash-locked requirements from the *.in source files (needs uv).
# Add/bump a dependency in requirements.in / requirements-dev.in, then run `make lock`.
# Use `make lock UPGRADE=1` to also refresh all transitive pins to the latest allowed versions.
LOCK_FLAGS = --universal --python-version 3.13 --generate-hashes --no-header --quiet $(if $(UPGRADE),--upgrade)
lock:
	uv pip compile requirements.in $(LOCK_FLAGS) -o requirements.txt
	uv pip compile requirements-dev.in -c requirements.txt $(LOCK_FLAGS) -o requirements-dev.txt
	uv pip compile requirements-release.in $(LOCK_FLAGS) -o requirements-release.txt
	uv pip compile requirements-semgrep.in $(LOCK_FLAGS) -o requirements-semgrep.txt

# Cleanup
clean:
	@echo "Cleaning up..."
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name "htmlcov" -exec rm -rf {} +
	rm -f .coverage coverage.xml

# Run target
run:
	@echo "Applying database migrations..."
	FLASK_APP=app.py $(PYTHON) -m flask db upgrade default@head
	@echo "Applying org-schema migrations for all organizations..."
	FLASK_APP=app.py $(PYTHON) -m flask migrate-org-schemas
	@echo "Starting backend application..."
	$(PYTHON) app.py

start: run

# Format target
format:
	@echo "Formatting Python files with Ruff..."
	$(PYTHON) scripts/format.py