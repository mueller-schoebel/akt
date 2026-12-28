# Backend Integration Testing Guide

Test how multiple backend components work together through APIs and databases.

## What is a Backend Integration Test?

Tests multiple backend components together (e.g., routes, services, models) with a real database and mock external services.

- Slower than unit tests (~100-500ms)
- Tests database transactions and API endpoints
- Catches integration bugs unit tests miss

## Test Structure

Integration tests are co-located directly within the component directories under `app/features/<feature>/api/` or `app/features/<feature>/domain/`:

```text
App/Backend/app/features/membership/auth/api/
├── routes.py
└── test_routes.py  # Acts as api integration test
```

## Running Tests

Run pytest pointing to the features folder or specific test file:

```bash
cd App/Backend
pytest app/ -v                                                        # Run all tests
pytest app/features/membership/auth/api/test_routes.py -v             # Specific file
```

## Example: Authentication Flow

```python
import pytest
from app import create_app, db

@pytest.fixture
def client():
    """Test client with real database."""
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.drop_all()

class TestAuthFlow:
    def test_register_then_login(self, client):
        """User can register and login."""
        # Register
        register = client.post('/api/auth/register', json={
            'username': 'newuser',
            'email': 'new@example.com',
            'password': 'SecurePass123!'
        })
        assert register.status_code == 201

        # Login
        login = client.post('/api/auth/login', json={
            'username': 'newuser',
            'password': 'SecurePass123!'
        })
        assert login.status_code == 200
        token = login.get_json()['access_token']

        # Access protected route
        profile = client.get(
            '/api/profile',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert profile.status_code == 200

    def test_wrong_password_fails(self, client):
        """Login fails with incorrect password."""
        client.post('/api/auth/register', json={
            'username': 'user', 'password': 'CorrectPass123!'
        })

        response = client.post('/api/auth/login', json={
            'username': 'user', 'password': 'WrongPass123!'
        })
        assert response.status_code == 401
```

## Test Fixtures

Common backend fixtures (e.g., getting an admin auth token) are located in `conftest.py`:

```python
@pytest.fixture
def admin_token(client):
    """Get admin token."""
    response = client.post('/api/auth/login',
        json={'username': 'admin', 'password': 'admin'})
    return response.get_json()['access_token']
```

## Related Documentation

- [Testing Philosophy](../../../../documentation/strategy/testing/testing-philosophy.md) — Why we test
- [Unit Testing](../unit-testing.md) — Individual functions
- [Frontend Integration Testing](frontend-integration-testing.md) — UI component integration tests
- [Testing Best Practices](../testing-best-practices.md) — Patterns & conventions
