# Backend API Documentation Practices

This document defines backend API documentation principles and expectations.

## Auto-generated API docs

- Use Flask-RESTX model definitions for API contract.
- Expose Swagger UI on dev only at `/apidocs`.
- Keep API docs in sync with route and api_models code.

## Recommended process

1. Define request/response models in `app/api_models/*.py`.
2. Attach models to resources with `@namespace.expect(...)` and `@namespace.response(...)`.
3. Ensure every new endpoint includes:
   - input validation
   - example payloads
   - proper response codes
4. Keep error model definitions reusable and standardized.

## Benefits

- Always current documentation from code.
- Consumers can test APIs interactively.
- Lower maintenance overhead than hand-written OpenAPI files.
