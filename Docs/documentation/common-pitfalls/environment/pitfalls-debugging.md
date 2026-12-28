# Common Pitfalls - Debugging Checklist

## Frontend

- [ ] Network Tab: `/api/` in URLs
- [ ] Status codes (401, 404, 500)
- [ ] console errors (CORS, script)
- [ ] State in React DevTools

## Backend

- [ ] Flask log output
- [ ] `GET /apidocs` and `flask routes`
- [ ] postman/swagger test endpoint
- [ ] `pytest -v` for failing tests

## Environment

- [ ] PYTHONPATH includes project root
- [ ] env vars set (`SECRET_KEY`, `JWT_SECRET_KEY`)
- [ ] correct ports for backend/frontend
