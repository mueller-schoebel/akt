# In-Code Documentation Guide

All **exported** functions, components, classes, and modules must have documentation. This helps developers understand purpose, usage, and constraints without reading implementation.

## Quick Start

### Backend (Python)

```bash
cd App/Backend
source venv/bin/activate

# Validate locally
pydocstyle app/           # Check docstring compliance
pyright --verifytypes app/ # Check type hint coverage
mypy app/                  # Full type safety
```

**Format: Google-style docstrings with type hints**

```python
def get_prizes_for_year(year: int) -> list[Prize]:
    """
    Get all prizes registered for a given year.

    Filters prizes by year_id and sorts by day number.

    Args:
        year (int): The year to query prizes for.

    Returns:
        list[Prize]: Sorted list of prizes for the year.
    """
```

See [Backend Docstring Guide](../../../.github/agents/skills/code-quality/backend-docstring-guide.md) for detailed conventions.

### Frontend (TypeScript/React)

```bash
cd App/Frontend
npm run lint
```

**Format: JSDoc comments with @param and @returns**

```typescript
/**
 * Customer List Table Component
 *
 * Displays a table of customers with pagination and filtering.
 *
 * @param customers - Array of customer objects to display
 * @param onEdit - Callback when user clicks edit action
 * @param isLoading - Whether data is currently loading
 * @returns React element
 */
export function CustomerListTable({ customers, onEdit, isLoading }: CustomerListTableProps) {
  // Component implementation
}
```

See [Frontend Docstring Guide](../../../.github/agents/skills/code-quality/frontend-docstring-guide.md) for detailed conventions.

## CI/CD Validation

Documentation is validated on **every pull request** targeting `main` or `dev`:

| Layer        | Tools                           | Failure Result           |
| ------------ | ------------------------------- | ------------------------ |
| **Backend**  | `pydocstyle`, `pyright`, `mypy` | PR blocked if violations |
| **Frontend** | ESLint JSDoc rules              | PR blocked if violations |

Workflow: [.github/workflows/docs-validation.yml](../../../.github/workflows/tests.yml)

## What to Document

**Always document (exported code):**

- Public functions and methods
- React components
- Classes
- Exported types and interfaces
- Module-level purpose

**Usually skip (private code):**

- Functions prefixed with `_`
- Internal helper functions
- Local utility code
- Simple callbacks in component state

## Guidelines

- **Be concise**: 1-3 lines for simple functions, add details for complex behavior
- **Type hints required**: Python type hints on all public functions; TypeScript types auto-inferred
- **Include examples**: For complex components/hooks, add @example showing usage
- **Consistency**: Follow existing patterns in the codebase
- **Document year-scope**: If function filters by year, note that in description

## Related

- [Contributing Guide](../contributing-guide.md) — Workflow and commit standards
- [Backend Docstring Guide](../../../.github/agents/skills/code-quality/backend-docstring-guide.md) — Python convention details
- [Frontend Docstring Guide](../../../.github/agents/skills/code-quality/frontend-docstring-guide.md) — TypeScript convention details
