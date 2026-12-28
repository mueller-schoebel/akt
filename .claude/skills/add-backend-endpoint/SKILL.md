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

Process:

1. Capture requirements and acceptance criteria.
2. Define API schema in `App/Backend/app/api_models`.
3. Add service method in `App/Backend/app/services`.
4. Bind route in `App/Backend/app/routes` (only validation + delegation).
5. Enforce JWT/authorization for protected endpoints.
6. Honor Year context: `year_id`, active year scope.
7. Raise domain exceptions (`ValidationError`, `NotFoundError`, `AlreadyExistsError`, etc. from `app.core.shared.exceptions`) with an explicit `error_code` kwarg for every failure path — never a bare message. Add the matching `errors.<code>` translation key to both `shared.de.json` and `shared.en.json`. See "Error Handling" in `AGENTS.md`.
8. Create DB migration if schema has changed.
9. Write requirement-based tests in `App/Backend/tests`, including one asserting the response includes the expected `error_code`.

Output:

- Action plan and code task list.
- Checklist for done state and docs updates.
