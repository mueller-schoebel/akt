# HAP-23: Track prize status & propose delivery method — design

## Ticket correction

The ticket description states this depends on "HAP-15 (Account Mode)". HAP-15 is
not Account Mode — **HAP-22** implemented Account Mode (`CustomerAccount`, the
claim flow). This is a stale reference in the ticket; corrected here and via a
Jira comment. HAP-22 shipped in PR #361, so the dependency is met.

## What already exists

- `DrawAssignment` (`app/features/tombola/draw/domain/draw_assignment_model.py`,
  org bind) already has `status` (`"offen" | "problem" | "verteilt"`, default
  `"offen"`) and `delivery_method` (free-text string, default `"Versand"`).
- `DeliveryMethod` (`app/features/tombola/year/domain/delivery_method_model.py`,
  org bind, per-year) already models the org's configurable delivery-method
  list, seeded with `["Versand", "Abholung"]`.
- `Customer` already has structured address fields (`street`, `city`,
  `postal_code`) and `portal_account_id` (HAP-22).
- There is **no** FK from `DrawAssignment` to `Customer` — the link is
  `DrawAssignment.winning_number` + `draw_date.year` → `WinningNumber` →
  `WinningNumber.customer`.

## What this ticket adds

- `DrawAssignment.pending_change_request` (JSON, nullable, org-bind migration
  on top of head `a1d5e8f04c73`) — holds a proposed delivery-method/address
  change awaiting organizer approval. Shape:
  `{"delivery_method": str | null, "street": str | null, "city": str | null,
  "postal_code": str | null, "requested_at": ISO8601}` (only the changed
  fields are non-null).
- **Not** adding `address_snapshot` in this ticket. HAP-24 owns "freeze the
  address at assignment time" per its own AC1 and the accept/reject UI that
  writes to it; adding an unpopulated column here with no freeze logic would
  be scope creep. HAP-24 adds that column alongside the logic that fills it.

## Direct-edit vs. pending-approval rule (assumption, not spelled out in the AC)

The ticket doesn't say how to distinguish an initial, freely-editable choice
from a "later change" that must go through `pending_change_request`.
**Post-review correction**: the first version of this rule gated both
`delivery_method` and the address fields on the *edited assignment's* own
`status`, but `Customer.{street,city,postal_code}` is shared across every
assignment that customer holds — applying an address edit through one
`"offen"` assignment would silently change the shipping address already
recorded for a different, possibly already-`"verteilt"` assignment,
bypassing review entirely. Corrected rule:

- `delivery_method` (per-assignment): applies **directly** to
  `DrawAssignment.delivery_method` while `status == "offen"`, otherwise
  written to `pending_change_request`.
- `street`/`city`/`postal_code` (shared `Customer` row): **always** written
  to `pending_change_request`, regardless of the edited assignment's status,
  since a direct write here can't be scoped to "this assignment only".
- Submitting again overwrites any unresolved pending request on that
  assignment rather than stacking multiple.
- `delivery_method` must be one of the org's configured `DeliveryMethod`
  names for that assignment's year, and every field is length-checked
  against its column; submitting no recognized field is rejected rather
  than silently creating an empty pending request.

## API (customer-account-authenticated, org from URL — same pattern as the

HAP-22 claim flow: `@customer_account_required` + `get_public_org_session`)

- `GET /api/public/customer-portal/account/assignments/<org_slug>` — list the
  calling account's `DrawAssignment`s in that org (via
  `Customer.portal_account_id` → `WinningNumber.customer` →
  `DrawAssignment.winning_number`), each with `status`, `delivery_method`,
  current address, item name, and any pending request.
- `PUT /api/public/customer-portal/account/assignments/<org_slug>/<assignment_id>`
  — body: `{delivery_method?, street?, city?, postal_code?}`. Applies the
  direct-edit/pending-request branching above. 404 if the assignment isn't
  linked to the calling account's `Customer` in that org.

## Frontend (CustomerPWA)

`MyPrizesScreen` (`/kunde/:orgSlug/meine-preise`, authenticated) — lists
assignments with status badge, delivery-method selector (org's
`DeliveryMethod` list — fetched via `GET .../delivery-methods/<org_slug>`,
new lightweight read endpoint since the PWA has no session-scoped access to
that org-bind table today), and an address form. Shows a "pending review"
notice when `pending_change_request` is set.

## Deferred (documented, not blocking)

- No customer-facing notification (email) when a pending request is
  accepted/rejected — out of scope until a notification system exists.
- No UI to cancel a pending request once submitted (only overwrite by
  resubmitting).
- The address form (street/city/postal code) is plumbed end-to-end
  (mapper, service, backend model, `pending_change_request`), but
  `AssignmentCard` only exposes the delivery-method selector — no address
  input fields yet. Since address changes always go through organizer
  review (see the corrected rule above), shipping it without a UI is safe;
  wiring the form up is left for a follow-up rather than growing this
  ticket's frontend scope further.
