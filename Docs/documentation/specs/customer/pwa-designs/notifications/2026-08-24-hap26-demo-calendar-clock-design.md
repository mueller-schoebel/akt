# Design: HAP-26 — Demo Presentation Mode (CalendarClock Override)

**Date**: 2026-08-24
**Status**: Approved (self-approved under this session's autonomy authorization — see HAP-21's spec for the standing authorization note)
**Ticket**: HAP-26 (Story, Epic HAP-17 "Print Shop Export & Demo Mode")
**Classification**: Architectural (backend slice) — new persistent state and a new admin/public endpoint pair; no existing flow to modify. See "Scope" below for what this ticket deliberately does *not* include.

## Correcting two claims in the ticket description

The Jira ticket states two things that turned out not to hold up:

1. **"Design already specced in Docs/Documentation/Specs/customer-pwa.md (CalendarClock section)."** No such section exists in `customer-pwa.md` (confirmed by search) — the only two hits are the AC's own two bullet points. Treating the ticket's "singleton table `calendar_clock`" and endpoint-path claims as a real, pre-approved design would be building against a document that doesn't exist. This spec designs it fresh, using the same architectural patterns as the rest of the codebase.
2. **A literal "singleton table" would be actively wrong.** `Organization.is_demo` is enforced as a global singleton *today* (a partial unique index guarantees at most one active demo org), which might make "one global override row" look safe by coincidence — but the override's job is to change what `CalendarClock` returns for *one specific org's* calendar, resolved via `get_public_org_session(org_slug)` exactly like every other piece of org data. Storing it in a shared/global table would decouple it from the org it's meant to affect and would silently affect every org if the singleton constraint were ever relaxed. It belongs in the org's own Postgres schema, the same place `YearMetadata` already lives — not a new pattern, the existing one.

## Scope: backend only, admin slider UI deferred

AC #1 ("a date slider in demo orgs") implies an operator-facing control. Nothing about *where* that control lives is customer-facing — an admin/presenter operates it from the organizer side, not from `App/CustomerPWA`. Building a new mainline `App/Frontend` screen is a different design system, different commit scope (not `pwa`), and — per the same boundary HAP-24's own ticket description already calls out for its admin review UI — outside the PP team's CODEOWNERS self-merge path, needing regular mainline review.

This ticket therefore delivers the **complete backend** (override storage, service, both endpoints, `CalendarClock` wired to respect it) under `pwa` scope, fully tested end-to-end via the API. The admin slider UI itself is explicitly **out of scope here**, flagged as mainline follow-up work — exactly the same split HAP-24 already established as precedent in this backlog. The backend is independently testable and useful without it (e.g. via a raw `PUT` during manual demo setup, or once the mainline UI is built later).

## Design

### 1. `DemoCalendarOverride` model — new, org-scoped table

Lives in the org's own schema (`__bind_key__ = "org"`, like `YearMetadata`), one row per org (created lazily on first write, not migrated in with a seed row):

```python
class DemoCalendarOverride(Base):
    __tablename__ = "demo_calendar_override"
    id = db.Column(db.Integer, primary_key=True)
    simulated_date = db.Column(db.Date, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=..., onupdate=...)
```

`simulated_date IS NULL` means "no override, use the real date" — the reset state AC #2 requires.

### 2. `CalendarClock` — extended, not replaced

```python
@staticmethod
def get_open_door_count(year: int, simulated_date: date | None = None) -> int:
```

A new optional parameter, defaulting to `None` (real `date.today()` behavior, byte-for-byte unchanged for every existing caller that doesn't pass it). This is a more honest statement of HAP-20's forward-looking claim ("callers won't need to change") than the literal wording suggested: the function's *signature* gains one optional parameter, but no *existing* call site's behavior changes unless it opts in by passing a value. `PublicCalendarService.get_calendar` is the one caller that opts in, with a one-line change: look up the org's override before calling `CalendarClock`.

### 3. `DemoCalendarClockService` — `app/features/customer_portal/domain/demo_calendar_clock_service.py`

- `get_simulated_date(org_slug: str) -> date | None` — resolves the org via `get_public_org_session` (unauthenticated-safe, reused as-is), reads the single override row (or `None` if no row exists yet).
- `set_simulated_date(session: Session, simulated_date: date | None) -> date | None` — takes an already-resolved org session and upserts the single row. The PUT route obtains that session via `get_current_org_session()` (the existing JWT-driven `before_request` hook, already populated for any `@admin_required` request) — no slug resolution needed, exactly how every other admin route reaches its own org's data.

### 4. Endpoints (both under the existing `customer_portal_ns` namespace)

- `GET /api/public/customer-portal/calendar-clock/<org_slug>` — unauthenticated, returns `{"simulated_date": "2026-12-15" | null}`. Purpose: lets the public calendar view show a "Demo mode — Day X" banner so real visitors landing on the shared demo org aren't confused by doors that don't match the real date. Reuses `get_public_org_session`, so an unknown slug still raises `organization.not_found` consistently with every other public endpoint.
- `PUT /api/admin/customer-portal/calendar-clock` — `@admin_required` (the org-admin decorator, not `super_admin_required` — this is a per-org action, not a platform setting). Body `{"simulated_date": "2026-12-15" | null}`. Validates the date parses (`ValidationError`, `error_code="calendar.invalid_simulated_date"`) before writing.

**Amendment (post-final-review, 2026-08-24):** the review correctly flagged that nothing in the original design restricted this to demo orgs, despite AC #1 saying "a date slider **in demo orgs**" — as written, any org-admin could desync their real, live public calendar from the real date with no server-side signal. Fixed: the PUT route now rejects with `PermissionError(error_code="calendar.demo_only")` unless `Organization.is_demo` is true for the calling admin's org. The GET is left ungated (harmless — a non-demo org can only ever read back `null`, since the PUT is the only write path and it's now gated). Both new error codes (`calendar.invalid_simulated_date`, `calendar.demo_only`) were added to `App/Frontend/src/shared/i18n/locales/shared.{de,en}.json` — the mainline locale files, not `App/CustomerPWA`'s, since the consumer of this admin-only error is the (deferred) mainline admin slider UI, not the customer-facing PWA.

**Amendment (2026-12-28):** only the demo visitor (role `demo`) can use the admin route, because no other user can sign in to a demo org. GET now needs the demo org as well, and PUT accepts only December dates of the server's current year or an explicit `null`. The current rules are in [`demo-org.md`](../../../platform/demo-org.md), section 9.

This PUT endpoint is registered under `/api/admin/customer-portal` (a new path prefix, mirroring the ticket's own stated intent for the admin route, distinct from the existing public `/api/public/customer-portal` prefix) rather than folding it into the existing `settings_ns` (`/api/admin/settings`) — that namespace's own docstring states its settings are platform-global (`AppSetting`, no org scoping at all), which doesn't fit a per-org value.

### 5. `PublicCalendarService.get_calendar` — one-line integration

Before calling `CalendarClock.get_open_door_count(year)`, look up `DemoCalendarClockService.get_simulated_date(org_slug)` (same org session already open) and pass it through. No other change to the door-building logic.

## Testing

- `demo_calendar_clock_service_test.py`: get/set round-trip, defaults to `None` with no row yet, reset to `None` after being set, per-org isolation (two orgs' overrides don't leak into each other).
- `calendar_clock_test.py`: extend with cases passing an explicit `simulated_date` (overrides `date.today()` entirely — including a case where the simulated date is in a *different* year than `year`, to pin down the boundary behavior explicitly rather than leaving it implicit).
- Route tests: GET returns the stored value / `null`, PUT requires admin JWT (401/403 without one), PUT validates the date, PUT actually changes what the public calendar GET returns for that org (integration-style, proving the wiring end-to-end).

## Out of scope

- The admin slider UI itself (mainline `App/Frontend` follow-up, different commit scope, regular mainline review — precedent: HAP-24).
- Any change to `/api/demo/start`'s lifecycle (creation/expiry) — this ticket only adds a value one demo org's admin can toggle once it exists.
