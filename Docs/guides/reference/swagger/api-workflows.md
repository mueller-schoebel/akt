# API Workflows

Common end-to-end scenarios using the API.

## Workflow: Advent Calendar Sales & Draw

Typical workflow for running an Advent calendar raffle.

### 1. Authenticate

First, get a JWT token:

**POST /api/auth/login**

```json
{
  "username": "admin",
  "password": "<ADMIN_PASSWORD>"
}
```

Copy the `access_token` and [authorize in Swagger UI](getting-started.md#step-2-authorize-in-swagger-ui).

### 2. Register First Customers

For each person buying a ticket, create a customer:

**POST /api/customers**

```json
{
  "first_name": "Max",
  "last_name": "Mustermann",
  "street": "Musterstraße 1",
  "city": "Musterstadt",
  "postal_code": "12345",
  "notes": "Einzelkauf",
  "winning_numbers": [{ "number": 123, "year": 2024 }]
}
```

Repeat for each customer, assigning unique numbers.

### 3. Add Winning Numbers

Customer buys more tickets later?

**POST /api/customers/{id}/winning-numbers**

```json
{
  "number": 456,
  "year": 2024
}
```

### 4. Before The Draw: Verify All Numbers

Check all assigned numbers for that year:

**GET /api/customers/winning-numbers/year/2024**

This returns all customers with tickets for 2024.

### 5. The Draw: Find Winners

When numbers are drawn, quickly find the winners:

**GET /api/customers/winning-numbers/search?number=123&year=2024**

This returns the customer(customer) who own that winning number.

### 6. Update Customer Info

Customer moved?

**PUT /api/customers/{id}**

```json
{
  "street": "Neue Straße 99",
  "city": "Neue Stadt",
  "postal_code": "54321"
}
```

## Workflow: Bulk Customer Upload

Pre-populate customers before sales start:

1. Prepare CSV or JSON with customer data
2. [Create first customer](customer-operations.md#create-customer) via API to verify format
3. Repeat creation for each row in your data
4. Batch numbers assignment with [winning number endpoint](customer-operations.md#add-winning-number)

## Workflow: Customer Lookup

Customer calls asking "Did I win?"

1. Use [customer search](customer-operations.md#search-customers):
   - **GET /api/customers?search=LastName**
2. Verify customer details (address, etc)
3. Check their [winning numbers](customer-operations.md#get-all-winning-numbers-for-year):
   - **GET /api/customers/winning-numbers/year/2024**
4. Compare against today's draw results

## Workflow: Season Transition

Moving from 2024 to 2025:

1. Keep existing customers (they're still customers)
2. Existing winning numbers stay for 2024
3. New tickets get 2025 year on [winning number creation](customer-operations.md#add-winning-number):

   ```json
   {
     "number": 789,
     "year": 2025
   }
   ```

4. Queries still work for historical years

## Workflow: Data Verification

Before going live, verify your data:

1. **Total registered?**
   - GET /api/customers (no search) — See pagination info
   - Repeat pages until page has 0 results

2. **All numbers unique per year?**
   - GET /api/customers/winning-numbers/year/2024
   - Manually verify no duplicates

3. **Spot-check data:**
   - Search random customers: GET /api/customers?search=Name
   - Verify personal and address data

## Tips for Workflows

- **Automate batch operations** — Write a script to create many customers
- **Keep token fresh** — Get new token before long operations (tokens expire in 1 hour)
- **Use search before updates** — Always find the correct customer before modifying
- **Verify responses** — Check status code and response data after each operation

## Related Documentation

- [Getting Started](getting-started.md) — Authentication setup
- [Customer Operations](customer-operations.md) — All available endpoints
- [Common Errors](common-errors.md) — Troubleshooting
