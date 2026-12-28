# Definition of Done - Frontend

## 1. API and data flow

- [ ] API calls use the correct endpoint path.
- [ ] Response handling is consistent and not duplicated.
- [ ] Loading, error, and empty states are implemented.
- [ ] Every catch block resolves user-facing errors via `translateApiError(error, fallbackMessage)` — never `error.message`/`err.message` or a hardcoded string. Branching on failure type uses `error.errorCode`, not message text.

## 2. UI/UX

- [ ] Interaction flows are predictable and consistent.
- [ ] Errors are visible and action-oriented.
- [ ] Mobile and desktop are functionally validated.
- [ ] New admin flows define their usability events in `analyticsCatalog.ts`, or the PR states why none are needed (see [Usability tracking frontend](../documentation/ops/analytics/usability-tracking-frontend.md)).

## 3. Accessibility (A11y)

- [ ] Semantic structure is present (landmarks, labels, headings).
- [ ] Keyboard operability works for all key actions.
- [ ] Focus state is visible; focus order is logical.
- [ ] Contrasts and validation messages are perceivable.

## 4. Frontend tests

- [ ] Tests cover core logic and critical UI states.
- [ ] At least one failure scenario per new flow is tested.
- [ ] Typecheck and lint pass without errors.

## 5. Structural quality

- [ ] Components are small and clearly delineated.
- [ ] Repeated logic is extracted into hooks/utilities.
- [ ] Colocation: tests/styles/helpers live within the feature context.
