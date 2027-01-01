# API Endpoints Reference

Complete catalog of all REST API endpoints used by AdventskalenderTombola frontend and backend.

**Last updated:** 2026-04-19  
**Total endpoints:** 55  
**Authentication:** Endpoints require a JWT access token unless they are public or use another credential.
Public: the health checks, `/api/auth/login` and `/register`, `/api/demo/status` and `/start`, and parts of
`/api/public/customer-portal`. Refresh and logout accept the refresh cookie. The full list of `/api` routes that answer
without credentials is pinned in [`unauthenticated_api_audit_test.py`](../../../../App/Backend/app/core/shared/utils/unauthenticated_api_audit_test.py).

---

## Authentication (7 endpoints)

| Endpoint             | Method | Purpose                     |
| -------------------- | ------ | --------------------------- |
| `/api/auth/register` | POST   | Register new user           |
| `/api/auth/login`    | POST   | User login (access token in body, refresh token as HttpOnly cookie) |
| `/api/auth/refresh`  | POST   | Rotate refresh cookie (needs `X-CSRF-TOKEN`), returns new access token |
| `/api/auth/logout`   | POST   | User logout                 |
| `/api/auth/profile`  | GET    | Get current user profile    |
| `/api/auth/profile`  | PUT    | Update user profile         |
| `/api/auth/users`    | GET    | List all users (admin)      |

---

## Customers (10 endpoints)

| Endpoint                                           | Method | Purpose                          |
| -------------------------------------------------- | ------ | -------------------------------- |
| `/api/customers`                                   | GET    | List customers (paginated)       |
| `/api/customers`                                   | POST   | Create customer                  |
| `/api/customers/{id}`                              | GET    | Get customer by ID               |
| `/api/customers/{id}`                              | PUT    | Update customer                  |
| `/api/customers/{id}`                              | DELETE | Delete customer                  |
| `/api/customers/{customerId}/winning-numbers`      | POST   | Add winning number               |
| `/api/customers/{customerId}/winning-numbers`      | GET    | Get customer's winning numbers   |
| `/api/customers/winning-numbers/{winningNumberId}` | DELETE | Remove winning number            |
| `/api/customers/winning-numbers/year/{year}`       | GET    | Get all winning numbers for year |
| `/api/customers/winning-numbers/search`            | GET    | Search by ticket number          |

---

## Donators (5 endpoints)

| Endpoint             | Method | Purpose                   |
| -------------------- | ------ | ------------------------- |
| `/api/donators`      | GET    | List donators (paginated) |
| `/api/donators`      | POST   | Create donator            |
| `/api/donators/{id}` | GET    | Get donator by ID         |
| `/api/donators/{id}` | PUT    | Update donator            |
| `/api/donators/{id}` | DELETE | Delete donator            |

---

## Items/Prizes (8 endpoints)

| Endpoint                           | Method | Purpose                            |
| ---------------------------------- | ------ | ---------------------------------- |
| `/api/items`                       | GET    | List items (paginated, searchable) |
| `/api/items`                       | POST   | Create item                        |
| `/api/items/{id}`                  | GET    | Get item by ID                     |
| `/api/items/{id}`                  | PUT    | Update item                        |
| `/api/items/{id}`                  | DELETE | Delete item                        |
| `/api/items/{itemId}/blocks`       | POST   | Assign block to item               |
| `/api/items/blocks/{assignmentId}` | DELETE | Remove block assignment            |
| `/api/items/donator/{donatorId}`   | GET    | Get items by donator               |

---

## Blocks/Categories (5 endpoints)

| Endpoint           | Method | Purpose         |
| ------------------ | ------ | --------------- |
| `/api/blocks`      | GET    | List all blocks |
| `/api/blocks`      | POST   | Create block    |
| `/api/blocks/{id}` | GET    | Get block by ID |
| `/api/blocks/{id}` | PUT    | Update block    |
| `/api/blocks/{id}` | DELETE | Delete block    |

---

## Year Context (2 endpoints)

| Endpoint    | Method | Purpose                  |
| ----------- | ------ | ------------------------ |
| `/api/year` | GET    | Get current year context |
| `/api/year` | POST   | Set current year context |

---

## Year Metadata (4 endpoints)

| Endpoint                     | Method | Purpose               |
| ---------------------------- | ------ | --------------------- |
| `/api/years/{year}/metadata` | GET    | Get metadata for year |
| `/api/years/{year}/metadata` | POST   | Create year metadata  |
| `/api/years/{year}/metadata` | PUT    | Update year metadata  |
| `/api/years/{year}/metadata` | DELETE | Delete year metadata  |

---

## Draw/Raffle (4 endpoints)

| Endpoint                   | Method | Purpose                 |
| -------------------------- | ------ | ----------------------- |
| `/api/draws/{year}`        | POST   | Execute draw for year   |
| `/api/draws/{year}/latest` | GET    | Get latest draw result  |
| `/api/draws/{year}/all`    | GET    | Get all draws for year  |
| `/api/draws/id/{drawId}`   | GET    | Get specific draw by ID |

---

## Draw Assignments (1 endpoint)

| Endpoint                               | Method | Purpose                           |
| -------------------------------------- | ------ | --------------------------------- |
| `/api/draw-assignments/{assignmentId}` | PATCH  | Update assignment status/delivery |

---

## Delivery Methods (3 endpoints)

| Endpoint                                  | Method | Purpose                        |
| ----------------------------------------- | ------ | ------------------------------ |
| `/api/delivery-methods/{year}`            | GET    | List delivery methods for year |
| `/api/delivery-methods/{year}/custom`     | POST   | Create custom delivery method  |
| `/api/delivery-methods/custom/{methodId}` | DELETE | Delete custom delivery method  |

---

## Exports (1 endpoint)

| Endpoint                    | Method | Purpose                      |
| --------------------------- | ------ | ---------------------------- |
| `/api/exports/draws/{year}` | GET    | Download draw results as ZIP |

The year exports (`/api/exports/draws/{year}`, `/api/exports/draws/{year}/{type}`,
`/api/exports/print-shop/{year}` and `/api/exports/print-shop/{year}/qr-zip`) share a budget of 20
requests per minute per user and worker process; above it they answer 429 `auth.rate_limited`. Each
worker counts on its own, so with the default of 2 workers (`GUNICORN_WORKERS`) a user can reach up
to 40 requests per minute. The list of export types
(`/api/exports/draws/{year}/types`) is not limited.

---

## Summary by HTTP Method

| Method    | Count  | Endpoints                         |
| --------- | ------ | --------------------------------- |
| GET       | 22     | List, retrieve, search operations |
| POST      | 13     | Create, execute operations        |
| PUT       | 5      | Full update operations            |
| PATCH     | 1      | Partial update (assignments)      |
| DELETE    | 9      | Delete operations                 |
| **Total** | **55** |                                   |

---

## Query Parameters (Common)

| Parameter  | Used In          | Purpose                          |
| ---------- | ---------------- | -------------------------------- |
| `page`     | List endpoints   | Pagination page number (1-based) |
| `per_page` | List endpoints   | Items per page (default: 50)     |
| `search`   | Customers, Items | Text search filter               |
| `year`     | Year-specific    | Filter by tombola year           |
| `number`   | Winning numbers  | Search by ticket number          |

---

## Code References

- **Backend constants:** [`app/utils/api_endpoints.py`](../../../../App/Backend/app/core/shared/utils/api_endpoints.py)
- **Frontend constants:** [`src/shared/constants/api.ts`](../../../../App/Frontend/src/shared/constants/api.ts)
- **Backend routes:** [`app/routes/`](../../../../App/Backend/app/features/membership)
- **Frontend services:** [`src/shared/services/`](../../../../App/Frontend/src/shared/services)

---

## Deprecation Policy

Endpoints are deprecated via:

1. Communication in release notes
2. 2-week grace period
3. Removal in next major version

Current status: All endpoints are active (no deprecations).

---

## Release Coordination

1. Communication in release notes
2. 2-week grace period
3. Removal in next major version
