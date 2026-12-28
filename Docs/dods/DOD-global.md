# Definition of Done - Global

## 1. Spec -> Code -> Tests (Required)

- [ ] Business spec/acceptance criteria are documented.
- [ ] Every code change traces back to an acceptance criterion.
- [ ] Tests are derived from acceptance criteria.
- [ ] Traceability is visible (Spec <-> Code <-> Tests).

## 2. Error handling (Required)

- [ ] Error cases are explicitly handled (validation, external failures, edge cases).
- [ ] Error messages are clear for users/logs and not misleading.
- [ ] No silent failure swallowing without logging/response.

## 3. Security (Required)

- [ ] Inputs are validated and sanitized.
- [ ] Secrets are not stored in code.
- [ ] Auth/authz is verified for protected functions.
- [ ] Relevant dependency risks are addressed or documented.

## 4. Architecture quality (Required)

- [ ] Module boundaries are maintained (no layer violations).
- [ ] Modularity is improved or at least not degraded.
- [ ] Duplicate logic is extracted when reused.
- [ ] Code is colocated with business context, not spread across unrelated locations.

## 5. Test coverage (Required)

- [ ] Happy path, edge cases, and error paths are tested.
- [ ] Security-related paths are tested.
- [ ] No unjustified test skips/flaky tests.

## 6. Constants & Definitions (Required)

- [ ] Hardcoded endpoints/keys/values are extracted to centralized constants (see [extract-variables skill](../../.github/agents/skills/i18n/extract-variables.skill.md)).
- [ ] No magic strings in code; only centralized definitions used.
- [ ] Constant definitions follow naming convention (Backend: `DOMAIN_CONCEPT`, Frontend: `DOMAIN_OPERATION`).
- [ ] For Backend: use `app/config/constants.py` (business rules) or `app/utils/api_endpoints.py` (endpoints).
- [ ] For Frontend: use `src/shared/constants/` with appropriate module (api.ts, storage.ts, validation.ts, app.ts).
- [ ] Barrel export (`src/shared/constants/index.ts`) updated if new constants added (Frontend only).
