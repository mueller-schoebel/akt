# Customer Operations

Create, update, and search customers via the API.

**Prerequisite:** You must be [authorized](getting-started.md) with a valid JWT token.

## Create Customer

**Endpoint:** `POST /api/customers`

Request body:

```json
{
  "first_name": "Anna",
  "last_name": "Schmidt",
  "street": "Hauptstraße 42",
  "city": "Berlin",
  "postal_code": "10115",
  "notes": "Stammkundin seit 2020",
  "winning_numbers": [
    { "number": 123, "year": 2024 },
    { "number": 456, "year": 2024 }
  ]
}
```

**In Swagger UI:**

1. Navigate to **customers** → **POST /api/customers**
2. Click **"Try it out"**
3. Paste the JSON above (modify as needed)
4. Click **"Execute"**
5. Response shows the created customer with `id`

## Update Customer

**Endpoint:** `PUT /api/customers/{id}`

Only include fields you want to update:

```json
{
  "street": "Neue Straße 99",
  "postal_code": "10117",
  "notes": "Adresse aktualisiert"
}
```

**In Swagger UI:**

1. Navigate to **customers** → **PUT /api/customers/{id}**
2. Enter customer `id` in the parameter
3. Click **"Try it out"**
4. Paste the JSON with updates
5. Click **"Execute"**

## Search Customers

### Search by Name

**Endpoint:** `GET /api/customers?search=Schmidt`

Returns all customers matching "Schmidt" in first or last name.

### Search with Pagination

**Endpoint:** `GET /api/customers?page=1&per_page=20`

- `page`: Page number (starts at 1)
- `per_page`: Results per page (default: 10)

### Combined Search

**Endpoint:** `GET /api/customers?search=Max&page=1&per_page=10`

Searches for "Max" and returns page 1 with 10 results per page.

## Winning Numbers Management

### Add Winning Number

**Endpoint:** `POST /api/customers/{id}/winning-numbers`

```json
{
  "number": 789,
  "year": 2025
}
```

### Search by Winning Number

**Endpoint:** `GET /api/customers/winning-numbers/search?number=123&year=2024`

Returns the customer(s) with this winning number for that year.

### Get All Winning Numbers for Year

**Endpoint:** `GET /api/customers/winning-numbers/year/2024`

Returns all customers with winning numbers assigned for 2024.

## Delete Customer

**Endpoint:** `DELETE /api/customers/{id}`

Removes the customer. If the customer holds a winning number in a year that already has a draw, the customer is **anonymized instead** (#985): personal fields are cleared, the winning numbers of drawn years stay with the anonymized row, and winning numbers of years without a draw are deleted. Customers without drawn-year winning numbers are deleted together with their winning numbers. Both cases answer `204`.

**Use with caution** — This cannot be undone.

## Validation Rules

- **first_name**: Required, not empty
- **last_name**: Required, not empty
- **street, city, postal_code**: Required
- **winning_numbers**: Array, optional
  - **number**: Numeric, required if provided
  - **year**: Numeric (e.g., 2024), required if provided

## Related Documentation

- [Getting Started](getting-started.md) — JWT setup and basics
- [Common Errors](common-errors.md) — Error troubleshooting
- [API Workflows](api-workflows.md) — Real-world scenarios
