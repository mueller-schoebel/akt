# Unit Testing Guide

Write fast, focused unit tests for individual functions and components.

## What is a Unit Test?

Tests a **single function or component** in isolation, with all dependencies mocked.

**Characteristics:** Fast (<100ms), isolated, deterministic, focused on one behavior.

## Backend Unit Tests (Python)

### Test File Structure

Test files are co-located directly alongside the source code they test (in the same directory):

```text
App/Backend/app/features/membership/auth/domain/
├── user_model.py
├── test_user_model.py
├── user_service.py
└── test_user_service.py
```

### Running Tests

Run pytest targeting the `app/` directory (since the `tests/` directory is empty/not used):

```bash
cd App/Backend

pytest app/ -v                                               # All tests
pytest app/core/shared/utils/test_validation.py -v           # Specific file
pytest --cov=app app/                                        # With coverage
```

### Example

```python
# app/core/shared/utils/test_validation.py
import pytest
from app.core.shared.utils.validation import validate_username

class TestUsernameValidation:
    def test_valid_username(self):
        assert validate_username("valid_user") == True

    def test_invalid_username_too_short(self):
        assert validate_username("usr") == False

# app/features/membership/auth/domain/test_user_model.py
from app.features.membership.auth.domain.user_model import User

class TestUserModel:
    def test_password_hashing(self):
        user = User(username="testuser")
        user.set_password("PlainPassword123")
        assert user.check_password("PlainPassword123") == True
        assert user.check_password("WrongPassword") == False
```

## Frontend Unit Tests (TypeScript)

### Test File Structure

Colocate tests with components:

```python
src/components/
├── Login.tsx
└── Login.test.tsx
```

### Running Tests

```bash
cd App/Frontend

npm test                  # Watch mode
npm run test:run         # Single run
npm run test:coverage    # Coverage report
```

### Example

```typescript
// src/components/Login.test.tsx
import { render, screen } from '@testing-library/react'
import { vi } from 'vitest'
import { Login } from './Login'
import * as apiService from '@/services/apiService'

vi.mock('@/services/apiService')

describe('Login Component', () => {
  test('renders form fields', () => {
    render(<Login />)
    expect(screen.getByLabelText(/username/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument()
  })

  test('calls API on submit', async () => {
    vi.mocked(apiService.login).mockResolvedValue({ token: 'test' })

    render(<Login />)
    // ... fill form and submit

    expect(apiService.login).toHaveBeenCalled()
  })
})
```

## Mocking & Fixtures

**Backend (conftest.py):**

```python
import pytest
from app import create_app, db

@pytest.fixture
def client():
    """Test client for Flask app."""
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.drop_all()
```

**Frontend:**

```typescript
import { vi } from 'vitest'

vi.mock('@/services/apiService') // Mock entire module
vi.spyOn(apiService, 'login') // Mock single function
vi.restoreAllMocks() // Clean up
```

## Coverage Reports

**Backend:** `pytest --cov=app --cov-report=html app/`
**Frontend:** `npm run test:coverage`

Colors: 🟢 Covered | 🔴 Not covered | 🟡 Partially covered

## Related Documentation

- [Testing Philosophy](../../../documentation/strategy/testing/testing-philosophy.md) — Why we test
- [Testing Best Practices](testing-best-practices.md) — Naming, AAA pattern, assertion strategies
- [Backend Integration Testing](./integration/backend-integration-testing.md) — API integration tests
- [Frontend Integration Testing](./integration/frontend-integration-testing.md) — UI component integration tests
- [E2E Testing](e2e-testing.md) — Full user journeys
- [Testing Dumb Components](../component-testing/testing-dumb-components.md) — Testing presentational components & Ant Design pitfalls
