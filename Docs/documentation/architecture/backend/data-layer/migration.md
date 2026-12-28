# Backend Migration (Monolith -> Modular)

This document describes the migration principle from monolithic backend code to a modular layered architecture.

## Old structure (anti-pattern)

- Models and routes mixed in one file.
- Business logic executed directly in route handlers.
- Hard to maintain and hard to test.

## New structure (pattern)

- `app/models/*.py` for data models.
- `app/services/*.py` for domain logic.
- `app/api_models/*.py` for API contract models.
- `app/routes/*.py` for HTTP resource classes.

## Example migration

Before:

```python
# app/models/models.py
class User(db.Model): ...

# app/routes/auth_routes.py
@bp.route('/register')
def register():
    # validate
    # create user
    # commit
    # return
```

After:

```python
# app/models/user.py
class User(db.Model): ...

# app/services/user_service.py
class UserService:
    @staticmethod
    def create_user(...): ...

# app/routes/auth_routes.py
@auth_ns.route('/register')
class Register(Resource):
    @auth_ns.expect(register_model, validate=True)
    def post(self):
        user = UserService.create_user(...)
        return {'user': user.to_dict()}, 201
```

## Migration principles

- one concept per file
- route handler = orchestration only
- service methods are side-effect robust, raise explicit errors
- model methods manage persistence, but not HTTP details
