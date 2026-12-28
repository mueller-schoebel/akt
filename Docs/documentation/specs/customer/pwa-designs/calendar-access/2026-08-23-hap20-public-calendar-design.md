# Design: HAP-20 — Public Calendar & Daily Prizes

**Date**: 2026-08-23
**Status**: Implemented (see amendment below)

**Amendment (post-final-review, 2026-08-23):** the whole-branch review caught two correctness bugs in §3's original design: (1) it assumed one `DrawAssignment` per day, but the draw algorithm routinely produces several (more items than days is the normal configuration) — the day→assignment map silently dropped all but one; (2) the query had no filter to the *latest* `DrawResult` for the year, so a corrective re-draw (`force=True`, which creates a new `DrawResult` without deleting the old one) could surface a superseded winning number. §3 below is updated to the corrected, as-implemented design: each door now carries a `prizes: list[...]` (possibly empty), and the query resolves the latest `DrawResult` first. Also fixed in the same pass: the draw algorithm's `0` "no winner available" sentinel is now normalized to omit that prize rather than displaying the literal number `0`.
**Ticket**: HAP-20 (Story, Epic HAP-14 "Public Calendar View")
**Context**: First implemented ticket of the Customer PWA feature (HAP board). See `Docs/documentation/strategy/pp-team-integration.md` for the overall PP-team integration design and `Docs/documentation/specs/customer/customer-pwa.md` §4 US-1.1 for the acceptance criteria this implements.

## Goal

As an unauthenticated visitor, open the Advent calendar for a chosen org and year and see which doors (1-24) are open, with sponsor/prize/winning-number for open doors — no login, no PII.

Acceptance criteria (from the ticket):

1. Year switcher loads that year's data.
2. Future doors (`N > CalendarClock.get_today()`'s day) are locked.
3. Open doors (`N <= today`) show sponsor, prize, and the drawn winning number from `draw_assignments`.
4. No losing-ticket display, no personal data shown.

## Why this is architectural, not bounded

Two cross-cutting building blocks used by later PWA tickets as well (HAP-21, HAP-26) don't exist yet in the mainline codebase:

- **Unauthenticated org resolution.** The only existing org-scoping path (`app/core/shared/db/org_context.py`) is JWT-driven — a `before_request` hook reads `organization_id` from the token claims. There is no JWT for an anonymous PWA visitor; the only comparable precedent is the inline `Organization.query.filter_by(slug=org_slug, ...)` lookup inside `AuthService._authenticate()` (`app/features/membership/auth/domain/auth_service.py:60-108`), which has never been factored out for reuse.
- **`CalendarClock`.** Named explicitly in the ticket's acceptance criteria, but no such concept exists anywhere in the backend today (confirmed via full-codebase search). It has to be designed now, in a way HAP-26 (demo date override) can extend without changing call sites.

Both are new subsystems that don't have an existing flow to modify — hence architectural.

## Backend Design

### 1. `CalendarClock` — `app/core/shared/calendar_clock.py`

```python
class CalendarClock:
    @staticmethod
    def get_open_door_count(year: int) -> int:
        """Return how many doors (0-24) are open today for the given Advent year."""
```

Pure function of `date.today()` and `year`: returns `0` before December 1 of `year`, the current day-of-month while in December of `year`, and `24` from December 25 of `year` onward (and for any past year). No persistence, no simulated-date field — YAGNI for this ticket. HAP-26 will add a per-org `simulated_date` override; `get_open_door_count` is the seam that call sites already go through, so that ticket only needs to change this function's internals, not its callers.

### 2. Unauthenticated org resolution — `app/core/shared/db/org_context.py`

New function `get_public_org_session(org_slug: str) -> Session`:

- Looks up `Organization.query.filter_by(slug=org_slug, deleted_at=None).first()` (extracted from `AuthService._authenticate()`; that method is refactored to call the new shared function instead of duplicating the query).
- Raises `NotFoundError("Organization not found", error_code="organization.not_found")` if no match.
- On match, returns `get_org_session(organization.id)` (same schema-scoped session factory used by the JWT path) — same tenant isolation guarantee, different entry point.

### 3. `PublicCalendarService` — `app/features/customer_portal/domain/public_calendar_service.py` (new `domain/` layer)

`get_calendar(org_slug: str, year: int) -> list[dict]`:

1. `session = get_public_org_session(org_slug)` (propagates `organization.not_found`).
2. Verify a `YearMetadata` row exists for `year` in this org's schema; if not, raise `NotFoundError(error_code="calendar.year_not_found")`.
3. `open_count = CalendarClock.get_open_door_count(year)`.
4. Resolve the **latest** `DrawResult` for this year (`order_by(DrawResult.draw_at.desc()).first()`, same ordering `DrawService.get_latest_draw` uses) — a `force=True` re-draw creates a new `DrawResult` without deleting the old one, so querying assignments without pinning to a specific `draw_result_id` can surface a superseded winning number. If no `DrawResult` exists yet for the year, treat every day as having no assignments (not an error — a year can have `YearMetadata` before its draw runs).
5. Query `DrawAssignment` filtered to that `draw_result_id`, joined (eager-loaded) to `Item` and `Donator`, grouped by day-of-month (`draw_date`) — a day can carry **multiple** assignments (the draw algorithm assigns one row per item unit, and configurations with more items than days are normal), so the grouping must collect a list per day, not collapse to one.
6. Build a list of 24 door entries. For `day <= open_count`: `{day, locked: False, prizes: [{sponsor_name, item_name, winning_number}, ...]}` — `prizes` is `[]` if nothing has been drawn for that day yet. A `winning_number` of `0` (the draw algorithm's "pool exhausted, no winner assigned" sentinel — see `draw_assignment_model.py`'s docstring) is treated as no winner and that prize entry is omitted from the list rather than showing the literal `0`. For `day > open_count`: `{day, locked: True}` — no other keys, so no draw data leaks into the payload even by accident.

No `Customer` fields are ever read or serialized by this service — the query does not join `Customer`/`WinningNumber` at all, so there's no PII to accidentally leak.

### 4. Route

`GET /api/public/customer-portal/calendar/<org_slug>/<year>`, added to the existing `customer_portal_ns` namespace (`app/features/customer_portal/api/routes.py`, alongside `/status`). New Flask-RESTX response models in `api_models.py`: a `PublicCalendarPrize` model (`sponsor_name`, `item_name`, `winning_number`) nested as a list inside `PublicCalendarDoor` (`day`, `locked`, `prizes`).

### Error codes (new, both locale files)

- `errors.organization.not_found`
- `errors.calendar.year_not_found`

(Reuse `organization.not_found` in the refactored `AuthService` path too, if it doesn't already have an equivalent code — check during implementation.)

## Frontend Design (`App/CustomerPWA`)

No router added for this ticket (YAGNI — a single screen doesn't justify `react-router-dom`; `org_slug` is parsed directly from `window.location.pathname`, expecting `/kunde/<org_slug>`). Structure, following `.agents/AGENTS.md` §6 folder conventions:

- `src/services/publicCalendarService/publicCalendarService.ts` (+ `index.ts`) — fetch wrapper for the new endpoint, returns typed door list.
- `src/screens/PublicCalendarScreen/PublicCalendarScreen.tsx` (+ `.test.tsx`, `index.ts`) — year switcher (defaults to current year) + 24-door grid. Locked doors render greyed-out with no content; open doors show sponsor, prize, winning number.
- `src/i18n/locales/de.json` + `en.json` — own i18next instance (package-local, not the mainline `@shared/i18n/locales` alias, since `CustomerPWA` has no build-time access to that path), `de` as default language. Same key-naming convention as mainline for consistency if this ever merges into mainline post-practicum (see `pp-team-integration.md` §"Post-Practicum Consolidation Plan").

Error handling on the frontend follows the same rule as mainline (`.agents/AGENTS.md` §5): never render a raw error message; resolve `organization.not_found` / `calendar.year_not_found` through translated strings.

## Testing

- Backend: `public_calendar_service_test.py` — `CalendarClock` boundary cases (before December, mid-December, exactly day 24, after year ends), unknown `org_slug` → `organization.not_found`, unknown year → `calendar.year_not_found`, and an explicit assertion that no `Customer`/PII field ever appears in the returned dict. `routes_test.py` extended for the new route (happy path + both error cases → correct HTTP status + `error_code`).
- Frontend: Vitest/RTL for `PublicCalendarScreen` (locked vs. open door rendering, year-switcher triggering a re-fetch), MSW intercepting the service call (per `msw-testing` skill) rather than mocking the service module directly.

## Out of scope for this ticket

- `react-router-dom`, multi-screen navigation (Stage 2 / later PWA tickets).
- `CalendarClock` demo/simulated-date persistence (HAP-26).
- Guest/Account mode, `localStorage` observed numbers (HAP-21/HAP-22).
- Any write endpoint — this ticket is fully read-only.
