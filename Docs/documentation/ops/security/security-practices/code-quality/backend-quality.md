# Backend Quality Checks

Automated code quality, type hints, and testing for Python code.

## Setup

Backend checks are bundled via Makefile. Install development dependencies first:

```bash
cd App/Backend
make install-dev
```

> [!TIP]
> A unified root-level Makefile is also available. You can format the entire codebase (including Python via Ruff and frontend/config/docs files via Prettier) by running `make format` in the repository root. See the [Workspace Setup Guide](../../../../../guides/setup/environment/workspace-setup.md) for more details.

## Linting

### Run all linters

```bash
make lint
```

Runs all linters via `scripts/lint.py`. **Should** pass before committing.

**What it checks:**

- **ruff check** — Code style, conventions, imports, logic errors (PEP 8 + plugins)
- **mypy** — Type hints validation (catch type mismatches early)
- **bandit** — Security vulnerabilities (hardcoded secrets, SQL injection, weak crypto)
- **File lengths** — Enforces 200-line module limit

**Key rules:**

- Line length limit: **88 characters** (ruff/black standard)
- Type hints required on function parameters and return values where not obvious
- No unused imports or variables
- Docstrings for services/routes (complex domain logic); tests exempt
- Code style consistency (naming, line breaks, spacing)

**Configuration:**

- See `App/Backend/pyproject.toml`'s `[tool.pydocstyle]` section for docstring enforcement
- See `App/Backend/ruff.toml` for ruff configuration

### Run individual linters

For targeted debugging or CI workflows, run each linter separately:

```bash
make lint-files    # Check file line limits (max 200 lines)
make lint-ruff     # Run ruff (code style & import sorting)
make lint-mypy     # Run mypy (type hints checking)
make lint-bandit   # Run bandit (security checks)
make lint-pyright  # Run pyright (report-only, non-blocking — see Type Checking below)
```

### Type Checking

**mypy is the enforced type-checking gate** (`make lint-mypy`, part of `make lint` and CI) — a failing `mypy app/` blocks the build. See `App/Backend/mypy.ini` and its per-module `disallow_untyped_defs`/`disallow_any_generics` overrides for the phased strict-typing rollout (AT-195).

**pyright runs report-only** (`make lint-pyright`, also a non-blocking CI step) at `basic` mode (`App/Backend/pyrightconfig.json`). It was previously configured at `strict` mode but never actually invoked anywhere — wiring it up at strict surfaced over 7000 errors against the current codebase, confirming it had never run. `basic` mode is the realistic starting point (~850 errors); tightening it back toward `strict` is a future incremental effort, following the same per-module pattern as the mypy rollout.

### Fix linting errors

Auto-fix most style violations:

```bash
make lint-fix
```

This runs:

- `ruff check --fix app/` — Auto-fixes ~80% of style/import issues
- `ruff format app/` — Auto-formats code

Manually resolve remaining issues:

```bash
# Type hint issues
make lint-mypy

# Security issues
make lint-bandit

# File length violations
make lint-files
```

Common manual fixes:

- **Line length (88 chars)** — Break long lines with parentheses or line continuation; ruff format can help
- **Unused imports/variables** — Remove or use (even if just for clarity in tests)
- **Type hints** — Add explicit return types and parameter types to function signatures
- **Docstrings** — Add docstrings to functions/classes in services/ and routes/
- **Security issues** — Fix hardcoded secrets, refactor SQL queries, use secure libraries

## File Length Validation

```bash
make check-lines
```

Python files must not exceed **200 lines** (checked via `scripts/check_file_lengths.py`).

**What it enforces:**

- Module size limit (200 lines) to maintain readability and testability
- Single responsibility per file

**Exceptions:**
There are no exceptions to this rule for backend application modules inside the `app/` directory. All core files must fit within the 200-line limit. (Helper setups and pytest `conftest.py` configurations outside the application source code are automatically ignored by the validation script).

**Fix violations:**

- Split large files into smaller modules
- Extract methods or classes into separate files
- Organize related functionality logically

## Docstring Strategy

**Enforcement:**

- ✅ **Required** in `app/features/<feature>/domain/` (services & models), `app/features/<feature>/api/` (routes & schemas) — Domain logic, data contracts
- ❌ **Exempt** in `test_*.py` (co-located tests), `app/core/cli/` — Test names and help text are self-documenting

**Format (example):**

```python
def transfer_draw_prize(customer_id: int, prize_id: int) -> DrawAssignment:
    """Assign prize to customer from draw pool, enforcing year context.

    Args:
        customer_id: Winning customer ID
        prize_id: Prize to assign

    Returns:
        DrawAssignment record

    Raises:
        ValueError: If customer already won or prize unavailable
    """
```

````bash

## Tests

```bash
make test                   # Full suite with coverage
make test-quick             # Fast run without coverage
````

All tests must pass. Test coverage should be maintained or improved.

**What it validates:**

- Unit/service/route functionality
- Error handling and edge cases
- Integration behavior
- Regression prevention

**Run specific tests:**

```bash
./run_tests.sh --test test_auth.py
./run_tests.sh --test test_auth.py::test_login_success
```

**Debug failing tests:**

```bash
./run_tests.sh --verbose
```

## Workflow: Fixing Failures

If a check fails:

1. **Run the check** to identify the issue
2. **Fix:**
   - **Linting** — Update code style, add type hints, remove unused imports
   - **File length** — Refactor into smaller modules
   - **Tests** — Fix implementation bugs or update test expectations
3. **Re-run the check** to verify
4. **Commit**

## Running All Quality Checks

```bash
make lint && make test && make check-lines
```

See [Backend Testing Guide](../../../../../guides/testing/backend/backend-testing-local.md) for additional testing options.
