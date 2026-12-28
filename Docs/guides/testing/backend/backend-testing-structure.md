# Backend Test Structure

This file documents test organization and coverage expectations.

## File layout

Tests are co-located alongside the backend source code under the `app/core/` and `app/features/` directories:

```text
App/Backend/app/
├── conftest.py
├── core/
│   ├── cli/
│   │   └── test_cli.py
│   └── shared/
│       └── utils/
│           ├── test_cleanup.py
│           └── test_validation.py
└── features/
    └── <feature>/ (e.g., membership/auth)
        ├── api/
        │   └── test_routes.py
        └── domain/
            ├── test_token_blacklist_model.py
            ├── test_user_model.py
            └── test_user_service.py
```

## Test categories

- **Core/CLI Tests**: Tests command-line interface logic.
- **Shared Utils Tests**: Verifies common utilities (e.g., cleanups, input validation).
- **API Route Tests**: Verifies endpoint response logic, serialization, and namespaces.
- **Domain Model/Service Tests**: Validates business logic invariants and database state updates.

## Coverage targets

- overall >=70%
- auth >=90%
- models >=90%
- services >=85%
- utils >=90%

## Example

```python
def test_register_success(client, db_session):
    response = client.post('/api/auth/register', json={...})
    assert response.status_code == 201
```
