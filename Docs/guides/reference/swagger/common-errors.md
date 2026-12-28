# Common API Errors

Troubleshoot and fix common API errors.

## Missing Authorization Header (401)

**Error:** `401 Unauthorized - Missing Authorization Header`

**Causes:**

- Didn't click the "Authorize" button
- Token expired
- Token not properly formatted

**Solution:**

1. Click the "Authorize" button (🔐) at the top right
2. Enter token in format: `Bearer <your_token>`
3. Make sure there's a space between `Bearer` and the token
4. If token is old, get a [new one](getting-started.md#step-1-get-a-token)
5. Click "Authorize" again

## Token Has Expired (401)

**Error:** `401 Unauthorized - Token has expired`

**Cause:** Your JWT token validity period (default: 1 hour) has passed.

**Solution:**

1. [Get a new token](getting-started.md#step-1-get-a-token) via login
2. Click "Authorize" button
3. Paste the new token with `Bearer` prefix
4. Click "Authorize" again

## Validation Error (400)

**Error:** `400 Bad Request - Validation Error`

**Common causes:**

- Missing required field (e.g., `first_name`)
- Empty value in required field
- Wrong data type (e.g., string instead of number)

**Solution:**

1. Check all required fields are filled:
   - **Customer:** `first_name`, `last_name`, `street`, `city`, `postal_code`
   - **Winning Numbers:** `number` (numeric), `year` (numeric)
2. Ensure no fields have empty values
3. Re-check the data types
4. See detailed error message in response for specific field

## Winning Number Already Assigned (400)

**Error:** `400 Bad Request - Winning number already assigned`

**Cause:** This number + year combination is already taken.

**Solution:**

1. Choose a different number
2. Or use a different year
3. To find what's used, see [Winning Number Search](customer-operations.md#search-by-winning-number)

## Resource Not Found (404)

**Error:** `404 Not Found - Customer not found`

**Cause:** The customer ID doesn't exist.

**Solution:**

1. Verify the customer ID is correct
2. Search for the customer first:
   - Use [Customer Search](customer-operations.md#search-customers) to find the ID
3. Check if the customer was deleted

## Server Error (500)

**Error:** `500 Internal Server Error`

**Cause:** Server-side error (not your request's fault).

**Solution:**

1. Check backend server is running: `python app.py`
2. Check database is not corrupted
3. Review server logs for details
4. Restart the backend server

## Understanding Status Codes

| Code | Meaning      | When it happens               | Action                        |
| ---- | ------------ | ----------------------------- | ----------------------------- |
| 200  | OK           | GET request succeeded         | Data is in response           |
| 201  | Created      | POST request succeeded        | Resource created successfully |
| 204  | No Content   | DELETE request succeeded      | Resource deleted              |
| 400  | Bad Request  | Invalid data sent             | Fix the request data          |
| 401  | Unauthorized | Token missing/invalid/expired | Re-authorize                  |
| 404  | Not Found    | Resource doesn't exist        | Check ID or create resource   |
| 500  | Server Error | Backend error                 | Check server logs             |

## Debug Tips

1. **Copy the full error message** — It often tells you exactly what's wrong
2. **Check Swagger UI response** — Click the response to expand it and see details
3. **Use curl for testing** — Command-line requests help isolate issues:

   ```bash
   curl -X GET http://localhost:5000/api/customers \
     -H "Authorization: Bearer <token>"
   ```

4. **Check backend logs** — Terminal where `python app.py` runs shows detailed errors

## Related Documentation

- [Getting Started](getting-started.md) — Setup and authorization
- [Customer Operations](customer-operations.md) — API endpoints
- [API Workflows](api-workflows.md) — Real-world scenarios
