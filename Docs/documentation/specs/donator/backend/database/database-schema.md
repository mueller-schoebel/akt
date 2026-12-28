# Database Schema

## 📊 Database Schema

### Donator Table

| Column       | Type        | Nullable | Description                 |
| ------------ | ----------- | -------- | --------------------------- |
| id           | Integer     | No       | Primary key                 |
| name         | String(100) | No       | Donator's full name         |
| street       | String(100) | Yes      | Street name                 |
| house_number | String(20)  | Yes      | House number                |
| city         | String(100) | Yes      | City name                   |
| postal_code  | String(10)  | Yes      | Postal/ZIP code             |
| phone        | String(20)  | Yes      | Phone number                |
| email        | String(120) | Yes      | Email address               |
| created_at   | DateTime    | No       | Creation timestamp (UTC)    |
| updated_at   | DateTime    | No       | Last update timestamp (UTC) |

**Constraints:**

- Address fields (street, house_number, city, postal_code) are optional; only `name` is required.
- Email and phone are optional contact fields

### Model Implementation

**File:** `App/Backend/app/features/membership/donator/domain/models.py`

```python
class Donator(db.Model):
    __tablename__ = 'donators'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    # Address fields are optional in the current implementation
    street = db.Column(db.String(100), nullable=True)
    house_number = db.Column(db.String(20), nullable=True)
    city = db.Column(db.String(100), nullable=True)
    postal_code = db.Column(db.String(10), nullable=True)

    # Optional Fields
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'street': self.street,
            'house_number': self.house_number,
            'city': self.city,
            'postal_code': self.postal_code,
            'phone': self.phone,
            'email': self.email,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }
```

### Key Differences from Customer Model

- **Single `name` field** instead of `first_name` + `last_name`
- **`house_number` is a separate field** (not combined with street)
- **All address fields are optional** (only `name` is required)
- **No related entities** (no winning_numbers equivalent)
- **No unique constraints** (unlike customer's winning_number per year)
