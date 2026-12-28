# Customer Management Validation, Security, and Tests

## Validation rules

- Names: 1-100 chars, trimmed, non-empty
- Address: optional, max 1000 chars
- Notes: optional, max 5000 chars
- Winning number: integer >= 1
- Year: integer 2020-2100

## Security

- All endpoints require JWT auth
- Input validation to prevent SQL injection
- Data trimming to reduce XSS risk

## Tests

- Model tests: Customer + WinningNumber
- Service tests: create/update/delete + constraints
- Unique constraint test (number+year)
- Cascade delete test
- Pagination/search behavior tests

## 🚀 Migration

Database migration was created with:

```bash
flask db migrate -m "Add customer and winning_number tables"
flask db upgrade
```

Migration file: `migrations/versions/43d69d803404_add_customer_and_winning_number_tables.py`

## 🧪 Year Integration Tests

### Backend Tests

**File:** `tests/test_customer_routes.py`

```python
class TestCustomerYearFiltering:
    """Test cases for year-based customer filtering."""

    def test_get_customers_filtered_by_year(self, client, auth_headers):
        """Test customer list filtering by specific year."""
        # Create customers in different years
        customer_2023 = CustomerService.create_customer(...)
        CustomerService.add_winning_number(customer_2023.id, 100, 2023)

        customer_2024 = CustomerService.create_customer(...)
        CustomerService.add_winning_number(customer_2024.id, 200, 2024)

        # Test 2023 filter
        response = client.get('/api/customers?year=2023', headers=auth_headers)
        customer_ids = [c['id'] for c in response.get_json()['customers']]
        assert customer_2023.id in customer_ids
        assert customer_2024.id not in customer_ids

    def test_get_customers_uses_year_context_by_default(self, client, auth_headers):
        """Test that customer list uses YearContext when no year parameter is provided."""
        YearContext.set_current_year(2025)

        customer_2025 = CustomerService.create_customer(...)
        CustomerService.add_winning_number(customer_2025.id, 500, 2025)

        # Without year parameter → YearContext is used
        response = client.get('/api/customers', headers=auth_headers)
        customer_ids = [c['id'] for c in response.get_json()['customers']]
        assert customer_2025.id in customer_ids
```

**Test Coverage:**

- ✅ Filter by specific year
- ✅ Default to YearContext
- ✅ Filter winning numbers of a customer by year
- ✅ All winning numbers without year filter
- ✅ Year filter + search combined
- ✅ Year filter + pagination combined

**Run tests:**

```bash
cd App/Backend
pytest tests/test_customer_routes.py::TestCustomerYearFiltering -v
```

## 🚨 Important Notes

### Unique Constraint

The combination `(number, year)` is unique:

```python
# models/customer.py
__table_args__ = (
    db.UniqueConstraint('number', 'year', name='uq_winning_number_year'),
)
```

**Meaning:**

- ✅ Winning number 42 in year 2024 → Customer A
- ✅ Winning number 42 in year 2025 → Customer B (different year!)
- ❌ Winning number 42 in year 2024 → Customer C (Error: already assigned!)

### Test Fixture Adjustment

Important for tests! The `test_customer` fixture was adjusted:

```python
@pytest.fixture(scope='function')
def test_customer(app):
    """Create a test customer WITH winning number for current year."""
    with app.app_context():
        customer = Customer(...)
        db.session.add(customer)
        db.session.commit()

        # Important: Add winning number for current year!
        current_year = YearContext.get_current_year()
        CustomerService.add_winning_number(customer.id, 42, current_year)

        return {...}
```

**Reason:** Without winning number, the customer would not appear in year-filtered query!
