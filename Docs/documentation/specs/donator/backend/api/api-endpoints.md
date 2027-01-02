# API Endpoints

## 🔌 API Endpoints

All endpoints require JWT authentication (`Authorization: Bearer <token>`).

### Donator CRUD Operations

#### GET `/api/donators`

Get list of all donators.

**Response:** `200 OK`

```json
[
  {
    "id": 1,
    "name": "Max Mustermann",
    "street": "Musterstraße",
    "house_number": "123",
    "city": "Musterstadt",
    "postal_code": "12345",
    "phone": "+49 123 456789",
    "email": "max@example.com",
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:30:00Z"
  }
]
```

#### POST `/api/donators`

Create a new donator.

**Request Body:**

```json
{
  "name": "Max Mustermann",
  "street": "Musterstraße",
  "house_number": "123",
  "city": "Musterstadt",
  "postal_code": "12345",
  "phone": "+49 123 456789",
  "email": "max@example.com"
}
```

**Required Fields:**

- `name` (string, 2-100 chars)

**Optional Fields:**

- `street` (string, 2-100 chars)
- `house_number` (string, max 20 chars)
- `city` (string, 2-100 chars)
- `postal_code` (string, 5 digits)
- `phone` (string, max 20 chars)
- `email` (string, max 120 chars, valid email format)

**Response:** `201 Created`

```json
{
  "id": 1,
  "name": "Max Mustermann",
  "street": "Musterstraße",
  "house_number": "123",
  "city": "Musterstadt",
  "postal_code": "12345",
  "phone": "+49 123 456789",
  "email": "max@example.com",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

#### GET `/api/donators/{id}`

Get a single donator by ID.

**Path Parameters:**

- `id` (integer): Donator ID

**Response:** `200 OK`

```json
{
  "id": 1,
  "name": "Max Mustermann",
  "street": "Musterstraße",
  "house_number": "123",
  "city": "Musterstadt",
  "postal_code": "12345",
  "phone": "+49 123 456789",
  "email": "max@example.com",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

#### PUT `/api/donators/{id}`

Update an existing donator.

**Path Parameters:**

- `id` (integer): Donator ID

**Request Body:** (All fields optional for partial update)

```json
{
  "name": "Max Mustermann Updated",
  "email": "newemail@example.com"
}
```

**Response:** `200 OK`

```json
{
  "id": 1,
  "name": "Max Mustermann Updated",
  "street": "Musterstraße",
  "house_number": "123",
  "city": "Musterstadt",
  "postal_code": "12345",
  "phone": "+49 123 456789",
  "email": "newemail@example.com",
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T11:00:00Z"
}
```

#### DELETE `/api/donators/{id}`

Delete a donator. A donator that still has items (of any year) is refused with 409 and
`error_code` `donator.has_items`; row and logo stay unchanged.

**Path Parameters:**

- `id` (integer): Donator ID

**Response:** `204 No Content`

### HTTP Status Codes

| Method                    | Success        | Error Cases                    |
| ------------------------- | -------------- | ------------------------------ |
| GET /api/donators         | 200 OK         | -                              |
| POST /api/donators        | 201 Created    | 400 Bad Request (validation)   |
| GET /api/donators/{id}    | 200 OK         | 404 Not Found                  |
| PUT /api/donators/{id}    | 200 OK         | 400 Bad Request, 404 Not Found |
| DELETE /api/donators/{id} | 204 No Content | 404 Not Found, 409 Conflict    |

### Authentication

- JWT token required for all endpoints
- Include in header: `Authorization: Bearer <token>`
- Invalid/missing tokens return `401 Unauthorized`
