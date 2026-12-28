# Security & Permissions

## API Endpoints Access Rights

| Endpoint                   | Method | Auth Required | Admin Required |
| -------------------------- | ------ | ------------- | -------------- |
| `/api/draws/{year}`        | POST   | ✅            | ✅             |
| `/api/draws/{year}/latest` | GET    | ✅            | ❌             |
| `/api/draws/{year}/all`    | GET    | ✅            | ❌             |
| `/api/draws/id/{id}`       | GET    | ✅            | ❌             |
| `/api/draws/id/{id}`       | DELETE | ✅            | ✅             |

## JWT Token Requirements

```python
# Admin endpoints require role='admin' in JWT
from flask_jwt_extended import jwt_required, get_jwt

@jwt_required()
def post(self, year: int):
    claims = get_jwt()
    if claims.get('role') != 'admin':
        return {'error': 'Admin role required'}, 403
```

## Security Considerations

- Draw operations are restricted to admin users only
- Results are read-only for regular authenticated users
- All draw operations are logged with timestamps
- JWT tokens must be validated for each request
- Admin role verification is required for destructive operations (POST, DELETE)
