---
name: backend-docstring-guide
description: Reference for Google-style Python docstrings and type hints (modules, classes, functions) enforced by pydocstyle/pyright in this repo. Use when writing or reviewing new Flask backend code in App/Backend/app/.
---

# Backend Python Docstring & Type Hint Guide

Use when:

- Writing new Flask services, models, routes, or utilities
- Adding functions/methods to existing modules
- Refactoring code or creating new modules in `App/Backend/app/`
- Contributing to the API layer, data layer, or business logic

Format: Google-style docstrings (PEP 257 compliant, readable inline)

---

## Module-Level Docstrings

**Required for:** All `.py` files in `app/` (except `__init__.py` in leaf directories)

**Format:**

```python
"""
Brief one-liner describing the module's purpose.

Longer description explaining the module's role in the system,
what it provides, and how it integrates with other layers.

Examples:
    Quick usage example if helpful for understanding the module's API.
"""
```

**Example from project:**

```python
# app/services/export_service.py
"""
Export service for generating Excel reports from draw results.

Provides function `export_draws_to_excel(year, output_path=None)` which
generates a single XLSX file with four sheets: prizes, customers, draws, assignments.
Handles file I/O, data formatting, and temporary file cleanup.
"""
```

---

## Class Docstrings

**Required for:** All public classes

**Format:**

```python
class MyClass:
    """
    Brief one-liner describing the class's purpose.

    Longer description explaining responsibility, when to use it,
    and any constraints or assumptions.

    Attributes:
        attr1 (type): Description of attribute 1.
        attr2 (type): Description of attribute 2.
    """
```

**Example from project:**

```python
class DrawAssignment(db.Model):
    """
    Model for storing individual draw assignments.

    Represents a single prize awarded to a customer during a draw.
    Includes draw process metadata and result confirmation status.

    Attributes:
        id (int): Primary key.
        draw_result_id (int): Foreign key to DrawResult (parent draw event).
        customer_id (int): Foreign key to Customer (winner).
        item_id (int): Foreign key to Item (prize).
        draw_order (int): Sequence number in draw event (1-based).
        confirmed (bool): Whether the assignment has been confirmed by donor.
    """
```

---

## Function/Method Docstrings

**Required for:** All public functions and methods

**Format:**

```python
def my_function(param1: str, param2: int) -> dict:
    """
    Brief one-liner describing what the function does.

    Longer description explaining the behavior, side effects,
    any constraints, or important domain logic.

    Args:
        param1 (str): Description of param1 and valid values.
        param2 (int): Description of param2. Defaults to 10 if omitted.

    Returns:
        dict: Description of return value structure.

    Raises:
        ValueError: When param1 is empty string.
        DatabaseError: If DB connection fails.

    Examples:
        >>> result = my_function("test", 5)
        >>> result["status"]
        "success"
    """
```

**Example from project:**

```python
def authenticate_user(username: str, password: str) -> dict | None:
    """
    Authenticate user with username or email and password.

    Verifies password against bcrypt hash. Returns user data if successful.
    Logs failed attempts for security auditing.

    Args:
        username (str): Username or email address.
        password (str): Plain-text password to verify.

    Returns:
        dict | None: User object {id, username, email, role} if auth succeeds,
                    None if username not found or password incorrect.

    Raises:
        ValueError: If username or password is empty.
    """
```

---

## Type Hints

**Required for:** All public function signatures and class attributes

**Rules:**

- Use type hints on all parameters and return values
- Use modern Python 3.11+ union syntax: `str | None` instead of `Optional[str]`
- Use `type[ClassName]` for class types
- Use `Callable[[ParamType], ReturnType]` for callbacks
- Import types from `typing` module for complex types

**Examples:**

```python
from typing import Callable
from datetime import datetime

def process_draw(year: int, callback: Callable[[str], None] | None = None) -> dict:
    """Process the draw for a given year."""
    pass

def find_customers(page: int = 1, limit: int = 50) -> list[Customer]:
    """Find customers with pagination."""
    pass

def validate_date(date_str: str) -> datetime | None:
    """Validate and parse ISO date string."""
    pass

class DrawService:
    """Service for managing draw operations."""

    def __init__(self, db_session: Session) -> None:
        """Initialize service with database session."""
        self.session = db_session

    def execute_draw(self, year: int) -> list[DrawResult]:
        """Execute draw for given year."""
        pass
```

---

## Common Patterns in AdventskalenderTombola

### Year-Scoped Operations

```python
def get_prizes_for_year(year: int) -> list[Prize]:
    """
    Get all prizes registered for a given year.

    Filters prizes by year_id and sorts by day number.
    Used during draw to determine prize pool for assignments.

    Args:
        year (int): The year to query prizes for.

    Returns:
        list[Prize]: Sorted list of prizes for the year.
    """
```

### Database Models

```python
class Customer(db.Model):
    """
    Model for customer records in a specific year.

    Tracks customer participation and winning numbers in the tombola draw.

    Attributes:
        id (int): Primary key.
        year_id (int): Foreign key to YearContext (required for multi-tenancy).
        email (str): Customer email address (unique per year).
        winning_number (int): The number drawn (1-24, unique per year).
        confirmed (bool): Whether customer confirmed prize acceptance.
    """
```

### Service Layer Operations

```python
class ExportService:
    """Service for exporting draw results to various formats."""

    def export_draws_to_excel(
        self,
        year: int,
        output_path: str | None = None,
    ) -> str:
        """
        Export draw results and metadata to Excel workbook.

        Generates four sheets: Prizes, Customers, Draws, Assignments.
        Includes all draw process metadata and transaction history.

        Args:
            year (int): Year to export data for.
            output_path (str | None): Path to save file. If None, uses temp directory.

        Returns:
            str: Path to generated Excel file.

        Raises:
            FileNotFoundError: If temp directory cannot be accessed.
            ValueError: If year has no draw results.
        """
```

### API Routes

```python
@draw_ns.route("/execute")
class DrawExecuteResource(Resource):
    """Resource for executing the draw process."""

    @jwt_required()
    def post(self) -> tuple[dict, int]:
        """
        Execute the draw for the current year.

        Enforces domain constraints: year must have prizes, all numbers drawn.
        Returns draw results and assignment metadata.

        Returns:
            tuple[dict, int]: Response {draw_results, assignments, total_prizes}
                            with HTTP 200 status.

        Raises:
            401: If JWT token missing or invalid.
            409: If draw already executed for this year.
        """
```

---

## Private vs. Public

**Public (document fully):**

- Functions/methods called from other modules
- Classes instantiated or used elsewhere
- Service layer operations
- API routes and schemas

**Private (minimal documentation):**

- Helper functions with `_` prefix
- Internal class methods
- Simple utility functions (if code is self-explanatory)

**Example:**

```python
def public_export_function(year: int) -> str:
    """Export draw results to Excel. See module docstring for details."""
    return _prepare_workbook(year)  # Private helper, no docstring needed


def _prepare_workbook(year: int) -> Workbook:
    """Internal helper to create Excel workbook structure."""  # Brief, internal-only
    pass
```

---

## Enforcement via CI/CD

- **Tool:** `pydocstyle` (Google-style enforcement)
- **Command:** `pydocstyle app/`
- **Config:** `pyproject.toml [tool.pydocstyle]`
- **Type checking:** `pyright --verifytypes app/` + `mypy app/`

**Local validation:**

```bash
# Check docstrings
pydocstyle app/

# Check type hints
pyright --verifytypes app/
mypy app/
```

**CI workflow:**

- Runs on every PR targeting `main` or `dev`
- Fails PR if docstrings missing on public symbols
- Fails PR if type hint violations detected

---

## Common Pitfalls (Learned)

1. **Missing module docstrings:**
   - Every `.py` file in `app/` needs a module docstring
   - Even if it only has one function, document the module's purpose

2. **Inconsistent return type documentation:**
   - If returning dict, document the keys and their types
   - ✗ Wrong: `Returns: dict`
   - ✓ Right: `Returns: dict with keys "status", "data", "errors"`

3. **Forgetting year_id scope:**
   - Document that year-scoped functions filter by year
   - Include year_id in Attributes list for models

4. **Private helper functions still documented:**
   - Use `_` prefix for private functions
   - Only add docstring if complex; most helpers don't need one

5. **Generic type hints:**
   - ✗ Wrong: `def get_items() -> list` (no type parameter)
   - ✓ Right: `def get_items() -> list[Item]` (specific type)

---

## Review Checklist

When reviewing code:

- [ ] All public functions have docstrings with Args, Returns, Raises
- [ ] Module-level docstrings explain file purpose
- [ ] Classes document Attributes with types
- [ ] Type hints present on all function signatures
- [ ] No `Any` types used unless explicitly justified
- [ ] Year-scoped operations document year_id behavior
- [ ] Examples in docstrings match actual usage
