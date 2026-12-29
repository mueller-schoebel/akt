# Customer Management API Endpoints

All endpoints require JWT authentication (`Authorization: Bearer <token>`).

## Customer CRUD Operations

### GET `/api/customers`

Get list of all customers with pagination and search.

**Query Parameters:**

- `page` (int, default=1): Page number
- `per_page` (int, default=50, max=100): Items per page
- `search` (string, optional): Search term (searches first and last name)

**Response:**

```json
{
  "customers": [
    {
      "id": 1,
      "first_name": "Max",
      "last_name": "Mustermann",
      "street": "Musterstraße 1",
      "city": "Musterstadt",
      "postal_code": "12345",
      "notes": "Stammkunde seit 2020",
      "data_origin": "organizer",
      "created_at": "2024-01-15T10:30:00Z",
      "updated_at": "2024-01-15T10:30:00Z",
      "winning_numbers": [
        {
          "id": 1,
          "customer_id": 1,
          "number": 123,
          "year": 2024,
          "created_at": "2024-01-15T10:35:00Z",
          "late_claimed_at": null
        }
      ]
    }
  ],
  "total": 50,
  "page": 1,
  "per_page": 50,
  "total_pages": 1
}
```

### POST `/api/customers`

Create a new customer.

**Request Body:**

```json
{
  "first_name": "Max",
  "last_name": "Mustermann",
  "street": "Musterstraße 1",
  "city": "Musterstadt",
  "postal_code": "12345",
  "notes": "Stammkunde",
  "winning_numbers": [
    { "number": 123, "year": 2024 },
    { "number": 456, "year": 2024 }
  ]
}
```

**Response:** `201 Created` + Customer object

### GET `/api/customers/<customer_id>`

Get customer by ID.

**Response:** `200 OK` + Customer object with winning numbers

### PUT `/api/customers/<customer_id>`

Update customer information.

**Request Body:**

```json
{
  "first_name": "Maximilian",
  "street": "Neue Straße 1",
  "postal_code": "54321"
}
```

**Response:** `200 OK` + Updated customer object

### DELETE `/api/customers/<customer_id>`

Delete a customer and all associated winning numbers.

**Response:** `204 No Content`

## Winning Number Operations

### POST `/api/customers/<customer_id>/winning-numbers`

Add a winning number to a customer.

**Request Body:**

```json
{
  "number": 789,
  "year": 2025
}
```

**Response:** `201 Created` + WinningNumber object

**Error Cases:**

- `404`: Customer not found
- `400`: Winning number already assigned for that year

### DELETE `/api/customers/winning-numbers/<winning_number_id>`

Remove a winning number from a customer.

**Response:** `204 No Content`

### GET `/api/customers/winning-numbers/year/<year>`

Get all winning numbers for a specific year.

**Response:** `200 OK` + Array of WinningNumber objects with customer info

### GET `/api/customers/winning-numbers/search?number=123&year=2024`

Find customer by winning number and year.

**Query Parameters:**

- `number` (int, required): Winning number
- `year` (int, required): Year

**Response:** `200 OK` + Customer object

## Customer endpoints

- `GET /api/customers` (page, per_page, search)
- `POST /api/customers`
- `GET /api/customers/<id>`
- `PUT /api/customers/<id>`
- `DELETE /api/customers/<id>`

## Winning number endpoints

- `POST /api/customers/<id>/winning-numbers`
- `DELETE /api/customers/winning-numbers/<id>`
- `GET /api/customers/winning-numbers/year/<year>`
- `GET /api/customers/winning-numbers/search?number=X&year=Y`

## Usage examples

- Create customer with number:
  - `POST /api/customers` + body {first_name, last_name, address, winning_numbers: [{number: 123, year: 2024}]}
- Lookup by number:
  - `GET /api/customers/winning-numbers/search?number=123&year=2024`
