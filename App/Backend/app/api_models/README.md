# API Models (Flask-RESTX)

Modulare API Model Definitionen für automatische Swagger/OpenAPI Dokumentation.

## 📁 Struktur

```
api_models/
├── __init__.py          # Central exports
├── common_models.py     # Gemeinsame Models (Error, Message, Health)
├── user_models.py       # User-bezogene Models
└── auth_models.py       # Authentication Models
```

## 🎯 Verwendung

### Import

```python
from app.api_models import register_model, user_model, error_model
```

### In Routes verwenden

```python
@auth_ns.route('/register')
class Register(Resource):
    @auth_ns.expect(register_model, validate=True)  # Request Body Validierung
    @auth_ns.response(201, 'Success', register_response)  # Response Schema
    @auth_ns.response(400, 'Error', error_model)  # Error Schema
    def post(self):
        data = auth_ns.payload  # Validated data
        # ...
```

## 📋 Verfügbare Models

### Common Models (`common_models.py`)

- `error_model` - Fehler-Response
- `message_model` - Success-Message
- `health_response` - Health-Check Response

### User Models (`user_models.py`)

- `user_model` - User Entity (id, username, email, role, etc.)

### Auth Models (`auth_models.py`)

- `register_model` - Registration Request
- `register_response` - Registration Response
- `login_model` - Login Request
- `login_response` - Login Response (mit Tokens)
- `token_response` - Token Refresh Response
- `refresh_response` - Access Token Response
- `profile_response` - User Profile Response
- `update_profile_model` - Profile Update Request
- `update_profile_response` - Profile Update Response
- `users_list_response` - Admin: User List Response

## ✨ Vorteile

✅ **Modular:** Jede Domäne in eigener Datei
✅ **Type-Safe:** Python-Typen statt YAML
✅ **Automatisch:** Swagger-Doku wird generiert
✅ **Validierung:** Request Bodies werden automatisch validiert
✅ **Wiederverwendbar:** Models können in mehreren Endpoints genutzt werden

## 🔧 Neues Model hinzufügen

1. **Model definieren** in passender Datei:

```python
# auth_models.py
password_reset_model = api.model('PasswordReset', {
    'email': fields.String(required=True, description='User email'),
    'token': fields.String(required=True, description='Reset token'),
    'new_password': fields.String(required=True, description='New password')
})
```

2. **In `__init__.py` exportieren:**

```python
from app.api_models.auth_models import password_reset_model

__all__ = [
    # ...
    'password_reset_model',
]
```

3. **In Route verwenden:**

```python
@auth_ns.route('/reset-password')
class PasswordReset(Resource):
    @auth_ns.expect(password_reset_model, validate=True)
    def post(self):
        # Implementation
```

## 📖 Weiterführende Links

- [Flask-RESTX Dokumentation](https://flask-restx.readthedocs.io/)
- [Swagger/OpenAPI Specification](https://swagger.io/specification/)
