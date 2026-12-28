# Customer Management Backend Year Integration

## 🏗️ Backend Implementation

### 1. Customer Service

**File:** `app/features/membership/customer/domain/services.py`

```python
def get_all_customers(page=1, per_page=50, search_query=None, year=None):
    """
    Get all customers with pagination and optional search.

    NOTE: The year parameter is NOT used for filtering customers.
    All customers are returned regardless of year.
    The year parameter is only used in the route to filter winning numbers
    when calling customer.to_dict(year=year).

    Args:
        page: Page number for pagination
        per_page: Items per page
        search_query: Search term for name/email
        year: Not used for filtering (kept for API compatibility)

    Returns:
        Tuple of (customers list, total count)
    """
    query = Customer.query

    # Do NOT filter by year - show all customers
    # The year filtering happens at the winning_numbers level in to_dict()

    # Apply search filter
    if search_query:
        search = f"%{search_query}%"
        query = query.filter(
            db.or_(
                Customer.first_name.ilike(search),
                Customer.last_name.ilike(search),
                Customer.email.ilike(search)
            )
        )

    # Pagination
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    return pagination.items, pagination.total
```

**Important Details:**

- `year`-Parameter is **NOT** used for customer filtering
- All customers are returned (only search and pagination)
- Year filtering occurs in `to_dict()` at the winning numbers level

### 2. Customer Routes

**File:** `app/features/membership/customer/api/routes.py`

```python
@customer_ns.route("")
class CustomerList(Resource):
    @customer_ns.param('year', 'Filter by year (defaults to current year from YearContext)', type=int)
    def get(self):
        """Get list of all customers."""
        year = request.args.get('year', None, type=int)

        # Use YearContext if no year provided
        if year is None:
            year = YearContext.get_current_year()

        customers, total = CustomerService.get_all_customers(
            page=page, per_page=per_page, search=search, year=year
        )

        return {
            'customers': [c.to_dict(include_winning_numbers=True, year=year) for c in customers],
            'total': total,
            'year': year  # Return which year was used
        }
```

**API Behavior:**

- `GET /api/customers` → uses `YearContext.get_current_year()` (default: 2025)
- `GET /api/customers?year=2024` → all customers, but winning numbers only for 2024
- Response includes `year` field for transparency

**Year Filtering on Two Levels:**

1. **Service-Level:** All customers are returned (NO filtering)
2. **Model-Level:** Winning numbers are filtered by year in `to_dict()`
