# Definition of Done - Backend

## 1. Code quality

- [ ] Linting passes (`make lint` — runs all checks: ruff, mypy, bandit, file lengths)
  - Individual linters: `make lint-files`, `make lint-ruff`, `make lint-mypy`, `make lint-bandit`
- [ ] File line limits enforced (`make lint-files` — 200 lines max)
- [ ] Type hints present where not obvious
- [ ] Code style is consistent with project standards

→ See [Backend Quality Checks](../documentation/ops/security/security-practices/code-quality/backend-quality.md) for linting setup & fix procedures

## 2. Layers and modularity

- [ ] Route -> Service -> Model separation is enforced.
- [ ] No direct DB logic in routes.
- [ ] Business rules are implemented in services, not transport code.

## 3. Error handling

- [ ] Validation errors return clear, stable API responses.
- [ ] Every raised domain exception (`ValidationError`, `NotFoundError`, `AlreadyExistsError`, etc.) passes an explicit `error_code` kwarg — not just a message.
- [ ] Each new `error_code` has a matching `errors.<code>` translation key in both `shared.de.json` and `shared.en.json`.
- [ ] Unexpected errors are logged and handled safely.
- [ ] Error paths are covered by tests, including asserting the response `error_code`.

## 4. Security

- [ ] Input validation and sanitization are implemented.
- [ ] Auth/authz is active on protected endpoints.
- [ ] No SQL injection risk from unsafe query construction.

## 5. Data and migrations

- [ ] Schema changes are accompanied by migrations.
- [ ] Migrations are reproducible locally and in CI.
- [ ] Data context (e.g., year scope) is correctly enforced.

## 6. Backend tests

- [ ] Unit/service/route tests exist for new domain logic.
- [ ] Happy path, edge cases, and error cases are covered.
- [ ] Code coverage thresholds are met.
- [ ] Tests pass locally (`make test`)
