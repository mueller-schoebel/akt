# Testing Setup

Running tests for both backend and frontend.

## Backend Testing

Backend tests use pytest.

### Run All Tests

```bash
cd App/Backend

# With venv activated
pytest
```

### Run Specific Test File

```bash
pytest tests/test_auth.py
```

### Run with Coverage

```bash
pytest --cov=app
```

Shows code coverage percentage.

### Test Output

Successful tests show:

```bash
test_user_creation PASSED
test_user_login PASSED
test_authorization PASSED

============ 3 passed in 0.45s ============
```

## Frontend Testing

Frontend tests use Vitest and React Testing Library.

### Run Tests (Watch Mode)

```bash
cd App/Frontend

npm test
```

Tests re-run on file changes.

### Run Tests Once

```bash
npm run test:run
```

Runs all tests and exits.

### Run with Coverage

```bash
npm run test:coverage
```

Generates coverage report in `coverage/` directory.

## Test Files

### Backend

```text
App/Backend/tests/
├── test_auth.py
├── test_models.py
├── test_api.py
└── ...
```

### Frontend

```text
App/Frontend/src/
├── components/
│   ├── Button.tsx
│   └── Button.test.tsx
├── utils/
│   ├── helpers.ts
│   └── helpers.test.ts
└── ...
```

## Writing Tests

### Backend (pytest)

```python
def test_user_creation(app):
    """Test creating a new user"""
    from app.models import User

    user = User(username='test', email='test@example.com')
    user.set_password('password123')

    assert user.username == 'test'
    assert user.verify_password('password123')
    assert not user.verify_password('wrong')
```

### Frontend (Vitest + React Testing Library)

```typescript
import { render, screen } from '@testing-library/react'
import { Button } from './Button'

describe('Button', () => {
  it('renders with correct text', () => {
    render(<Button>Click me</Button>)
    expect(screen.getByText('Click me')).toBeInTheDocument()
  })
})
```

## Debugging Tests

### Backend

```bash
# Run with verbose output
pytest -v

# Run with print statements visible
pytest -s

# Stop at first failure
pytest -x
```

### Frontend

```bash
# Run with verbose output
npm run test:run -- --reporter=verbose

# Run specific test file
npm run test:run tests/specific-test.ts
```

## CI/CD Tests

Tests run automatically in GitHub Actions:

- On every push to any branch
- On every pull request
- Listed in workflow logs

See `.github/workflows/` for configuration.

## Related Documentation

- [Backend Setup](../backend/backend-setup.md)
- [Frontend Setup](../frontend/frontend-setup.md)
- [Backend Troubleshooting](../backend/backend-troubleshooting.md)
- [Frontend Troubleshooting](../frontend/frontend-troubleshooting.md)
- [Common Setup Issues](../common-setup-issues.md)
