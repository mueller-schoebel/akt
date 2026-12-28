# Testing Best Practices

Conventions, patterns, and debugging for reliable tests.

## Test Naming

**Backend (Python):**

```python
# Files group related tests
test_models.py
test_auth.py
test_validation.py

# Functions: test_<function>_<scenario>_<expected>
def test_validate_email_empty_string_returns_false():
    pass

def test_login_invalid_credentials_returns_401():
    pass
```

**Frontend (TypeScript):**

```typescript
// Colocate with component: Component.test.tsx
describe('Login', () => {
  it('renders username and password fields', () => {})
  it('shows error on failed login', () => {})
  it('redirects to dashboard on success', () => {})
})
```

## Arrange-Act-Assert (AAA) Pattern

Every test follows this structure:

```python
def test_something():
    # ARRANGE: Set up data & mocks
    user_data = {'username': 'user', 'password': 'Pass123!'}

    # ACT: Perform action
    response = client.post('/api/auth/login', json=user_data)

    # ASSERT: Verify result
    assert response.status_code == 200
```

## Writing Good Assertions

```python
# ❌ Weak
assert user is not None
assert response.status_code != 500

# ✅ Strong
assert user.username == 'testuser'
assert response.status_code == 201
assert response.get_json()['email'] == 'test@example.com'
```

## Mocking Best Practices

**Backend:**

```python
from unittest.mock import patch

@patch('app.services.email_service.send_email')
def test_registration_sends_email(mock_send_email):
    mock_send_email.return_value = True
    response = client.post('/api/auth/register', json={...})
    assert mock_send_email.called
```

**Frontend (TypeScript):**

Prefer network-level interception via Mock Service Worker (MSW) over mocking service modules with `vi.mock`. MSW runs the actual service implementation and intercepts API calls.

```typescript
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'

// ✅ Mock responses by intercepting the network call
server.use(
  http.get('*/api/customers', () => {
    const customersResponse: ApiResponse<Customer[]> = {
      data: [],
      success: true,
      message: 'Retrieved',
      timestamp: new Date().toISOString(),
    }
    return HttpResponse.json(customersResponse)
  })
)

// For error responses, return the appropriate status and body
server.use(
  http.get('*/api/customers', () => {
    return new HttpResponse(JSON.stringify({ error: 'Not Found' }), {
      status: 404,
      headers: { 'Content-Type': 'application/json' },
    })
  })
)
```

**See also:**

- [Network-Level Interception with MSW](../../../../.github/agents/skills/testing/msw-testing.prompt.md)
- [TypeScript Type Safety in Tests](../../../../.github/agents/skills/testing/typescript-type-safety-tests.prompt.md)

## Test Isolation

✅ **Use function-scoped fixtures (fresh state per test):**

```python
@pytest.fixture(scope='function')  # Not 'module'!
def app():
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()

# Each test gets empty database
def test_user_exists(app):
    # ... independent of other tests
    pass
```

## Debugging Failed Tests

**Backend:** `pytest test_auth.py -s -v` (show output), `pytest test_auth.py --pdb` (debugger)

**Frontend:** Use `debug()` and `screen.logTestingPlaygroundURL()` from testing-library/react

## Common Test Failures

| Issue                           | Cause                  | Fix                                                        |
| ------------------------------- | ---------------------- | ---------------------------------------------------------- |
| "act() is not wrapping updates" | fireEvent not awaited  | Use `userEvent.setup()` and `await user.click()`           |
| "timeout waiting for element"   | API mock not set up    | Verify `vi.mocked(apiService.x).mockResolvedValue(data)`   |
| "no such table" error           | Missing model in tests | Add model to `tests/conftest.py` in `models_to_clean` list |

## Coverage Reports

**Generate:**

```bash
# Backend
pytest --cov=app --cov-report=html tests/

# Frontend
npm run test:coverage
```

**Colors:**

- 🟢 Green = Executed
- 🔴 Red = Never executed (gap!)
- 🟡 Yellow = Some branches untested

## Test Checklist

- [ ] Unit tests for new functions/components
- [ ] Integration test for full feature flow
- [ ] Error and edge case tests
- [ ] All tests pass individually
- [ ] All tests pass in full suite
- [ ] Coverage 70%+ and stable
- [ ] No flaky tests (run 3x, should pass all)
- [ ] Tests have clear docstrings
- [ ] No `skip()` markers (except TODOs)

## Related Documentation

- [Testing Philosophy](../../../documentation/strategy/testing/testing-philosophy.md) — Why we test
- [Unit Testing](unit-testing.md) — Individual functions & components
- [Backend Integration Testing](./integration/backend-integration-testing.md) — API integration tests
- [Frontend Integration Testing](./integration/frontend-integration-testing.md) — UI component integration tests
- [E2E Testing](e2e-testing.md) — Full user journeys
- [CI/CD Testing](../../../documentation/ops/devops/testing-ci-cd.md) — Test automation
