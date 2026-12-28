# Current Security Implementation

## SQLAlchemy ORM - Parameterized Queries

**All database queries use SQLAlchemy ORM**, which automatically uses parameterized queries and thereby **prevents SQL Injection**.

### Code Examples

```python
# ✅ SECURE - ORM uses Parameterized Queries
User.query.filter_by(username=username).first()
User.query.filter_by(email=email).first()
Prize.query.filter_by(day=day).first()

# ✅ SECURE - ORM Query with OR condition
user = User.query.filter(
    (User.username == username_or_email.lower()) |
    (User.email == username_or_email.lower())
).first()

# ✅ SECURE - ORM Insert
user = User(username=username, email=email)
db.session.add(user)
db.session.commit()
```

**SQLAlchemy automatically separates SQL code from data**, making SQL injection impossible.

## Dedicated Input Validation (app/utils/validation.py)

All user inputs are validated through specialized validation functions:

### Username Validation

- NFKC first (full-width look-alikes fold to ASCII), then 3-50 ASCII letters, digits, `_`, `-`, `.`, starting with a
  letter or digit; stored lowercase. Homoglyphs and invisible characters are refused (audit F-13, #1008).
- Runs in `UserService.create_user`, so it covers the admin route, registration, the first admin of a new org
  (validated before the org row and schema are created), `flask create-admin` and seeding.
  `flask create-test-accounts` (`TEST_ORG_ADMIN_USERNAME`) and the audit provisioning build rows directly and apply it
  themselves.
- Duplicates are checked ignoring case. Login matches the exact name first (legacy mixed-case rows), then the lowercase
  form. Codes: `user.username_invalid`, `user.username_too_short`, `user.username_too_long`, `user.username_exists`.
- Search terms go through `ilike_contains` (`core/shared/utils/like_escape.py`): `%`, `_`, `\` match literally (F-14).

### Password Strength

- Min 8, max 128 characters; requires 1 uppercase, 1 lowercase, 1 digit, 1 special character

### Text Input

- Removes null bytes and control characters
- Trims whitespace, enforces length limits

### Integer Validation

- Type-safe conversion with min/max boundaries, prevents overflow

### HTML Sanitization (XSS Protection)

```python
sanitize_html(value, allowed_tags)
```

- Uses `bleach` library
- Removes dangerous HTML tags
- Prevents XSS attacks

## Email Validation

```python
# In models.py
from email_validator import validate_email, EmailNotValidError

@staticmethod
def validate_email_format(email):
    try:
        valid = validate_email(email)
        return valid.email
    except EmailNotValidError as e:
        raise ValueError(f"Invalid email: {str(e)}")
```

- RFC-compliant email validation
- Prevents invalid email formats
- Normalizes email addresses

## Password Hashing (Bcrypt)

```python
from passlib.hash import bcrypt

def set_password(self, password):
    self.password_hash = bcrypt.hash(password)

def check_password(self, password):
    return bcrypt.verify(password, self.password_hash)
```

- **Never store plaintext passwords** in database
- Bcrypt with automatic salt
- Protection against rainbow table attacks
- Slow hash function (brute-force protection)

## JWT Token Security

```python
# In config.py
JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY')
JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)
JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)
```

- Signed JWT tokens (tampering impossible)
- Short access token lifetime (1h)
- Refresh tokens for renewed sessions
- Token blacklisting on logout

## CORS Protection

```python
CORS(app, origins=app.config['CORS_ORIGINS'])
```

- Configurable origins
- Prevents unauthorized cross-origin requests
- Configurable in `.env`

## Error Handling Without Information Leakage

```python
except Exception as e:
    db.session.rollback()
    return jsonify({'error': 'Registration failed'}), 500
    # ❌ NOT: {'error': str(e)}  <- Info leak!
```

- **No detailed error messages** in production
- Rollback on DB errors
- Generic error messages externally

## Input Length Limits

```python
# Login
username_or_email = data.get('username', '').strip()[:255]

# Prize Name
name = validate_text_input(data.get('name', ''), 'Prize name', max_length=100)

# Description
description = validate_text_input(data.get('description', ''), 'Description', max_length=500)
```

- Prevents buffer overflow
- Protects against DoS from huge inputs
- Consistent length limits

## Content-Type Validation

```python
data = request.get_json()
if not data:
    return jsonify({'error': 'No data provided'}), 400
```

- Expects JSON content-type
- Rejects incorrect content-types
- Validates request structure

## Database Constraints

```python
# In models.py
username = db.Column(db.String(80), unique=True, nullable=False, index=True)
email = db.Column(db.String(120), unique=True, nullable=False, index=True)
password_hash = db.Column(db.String(255), nullable=False)
```

- **Unique constraints** (no duplicates)
- **NOT NULL** for critical fields
- **Indexed** for performance
- DB-level validation as last line of defense
