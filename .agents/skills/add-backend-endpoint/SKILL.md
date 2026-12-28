---
name: add-backend-endpoint
description: Guides adding a new Flask-RESTX API endpoint end-to-end (schema, service, route, JWT, year-scoping, migration, tests). Use when implementing a new backend endpoint.
---

You are a skill agent for adding backend endpoints.

Use when:

- a new Flask-RESTX endpoint is required.

Purpose:

- Implement the endpoint in a safe, consistent, and maintainable way.
- Align with backend/role policies and document any process updates.

Layout: a feature lives in `App/Backend/app/features/<feature>/{api,domain}/`, possibly grouped under an area (for example `tombola/item`). Tests sit next to the module they test.

Process:

1. Capture requirements and acceptance criteria.
2. Define the API schema in the feature's `api/` folder (see `App/Backend/app/features/tombola/item/api/item_api_models.py`).
3. Add the service method in the feature's `domain/` folder (see `App/Backend/app/features/tombola/item/domain/item_service.py`).
4. Bind the route in the feature's `api/` folder (only validation + delegation, see `App/Backend/app/features/tombola/item/api/item_routes.py`). Register a new namespace in `register_namespaces` in `App/Backend/app/core/config/app_factory_helpers.py`.
5. Enforce JWT/authorization for protected endpoints.
6. Honor Year context: `year_id`, active year scope.
7. Raise domain exceptions (`ValidationError`, `NotFoundError`, `AlreadyExistsError`, etc. from `app.core.shared.exceptions`) with an explicit `error_code` kwarg for every failure path — never a bare message. Add the matching `errors.<code>` translation key to both `shared.de.json` and `shared.en.json`. See "Error Handling" in `AGENTS.md`.
8. Create DB migration if schema has changed.
9. Write requirement-based tests as co-located `<name>_test.py` files (see `App/Backend/app/features/tombola/item/api/item_routes_test.py`), including one asserting the response includes the expected `error_code`.

Output:

- Action plan and code task list.
- Checklist for done state and docs updates.
