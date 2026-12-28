# Swagger UI - Getting Started

Access and configure the interactive API documentation.

## Access Swagger UI

After starting the Flask backend:

```text
http://localhost:5000/apidocs
```

This opens the interactive API documentation built with Swagger/OpenAPI.

## JWT Authentication Setup

Protected endpoints (marked with 🔒) require a JWT token.

### Step 1: Get a Token

#### Option A: Via Swagger UI (Recommended)

1. Open [http://localhost:5000/apidocs](http://localhost:5000/apidocs)
2. Navigate to **auth** → **POST /api/auth/login**
3. Click **"Try it out"**
4. Enter credentials:

   ```json
   {
     "username": "admin",
     "password": "<ADMIN_PASSWORD>"
   }
   ```

5. Click **"Execute"**
6. Copy the `access_token` from the response

#### Option B: Via curl

```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "password": "<ADMIN_PASSWORD>"
  }'
```

Copy the `access_token` value from the response.

### Step 2: Authorize in Swagger UI

1. Click the **"Authorize"** button (🔐 lock icon) at the top right
2. In the popup:
   - Paste your token with format: `Bearer <your_token>`
   - Example: `Bearer eyJ0eXAiOiJKV1QiLCJhbGc...`
3. Click **"Authorize"**
4. Click **"Close"**

The lock icon should now appear **closed** for protected endpoints.

### Step 3: Use Protected Endpoints

You can now call any endpoint with a lock icon. The token is automatically included in the `Authorization` header.

## Token Expiration

JWT tokens have an expiration time (default: 1 hour).

**If you see:** `401 Unauthorized - Token has expired`

**Solution:**

1. Get a new token (repeat Step 1-2)
2. Click Authorize again with the new token

## Response Codes

Understanding API responses:

| Code | Meaning      | Example                            |
| ---- | ------------ | ---------------------------------- |
| 200  | OK           | GET succeeded                      |
| 201  | Created      | POST succeeded, resource created   |
| 204  | No Content   | DELETE succeeded                   |
| 400  | Bad Request  | Validation error in request data   |
| 401  | Unauthorized | Token missing, invalid, or expired |
| 404  | Not Found    | Resource does not exist            |
| 500  | Server Error | Server-side error                  |

## Related Documentation

- [API Workflows](api-workflows.md) — End-to-end scenarios
- [Customer Operations](customer-operations.md) — Create, update, search customers
- [Common Errors](common-errors.md) — Error troubleshooting
