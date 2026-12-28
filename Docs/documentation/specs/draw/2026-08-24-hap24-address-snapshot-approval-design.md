# HAP-24: Address snapshot & organizer approval workflow — design

Organizer-facing counterpart to HAP-23 (customer PWA). Lives entirely in
mainline (`App/Backend`, `App/Frontend`), outside the PP team's CODEOWNERS
scope — regular mainline PR process, commit scope `pwa` per the standing
instruction to keep PWA-initiative work trackable regardless of which app
the code physically lives in.

## What already existed (from HAP-23)

`DrawAssignment.pending_change_request` (JSON, nullable) — a customer-
submitted delivery-method/address change proposal, written by the PWA's
`propose_change` endpoint once an assignment is no longer `"offen"`.

## What this ticket adds

- `DrawAssignment.address_snapshot` (JSON, nullable, org-bind migration
  `e3f7a9c2d156` on top of HAP-23's `d92b6f1c4a85`).
- `POST /api/draw-assignments/<id>/accept-change` and `.../reject-change`
  (`@feature_permission_required("draws")`, same gate as the existing PATCH).
- Admin UI: Accept/Reject icon buttons (`PendingChangeActions`) wired into
  `DrawResults`'s `EntityList` via `additionalActions`, shown only on rows
  with an unresolved `pending_change_request`.

## Freeze trigger (assumption — the AC only said "on prize assignment")

A `DrawAssignment` can be created with no linked `Customer` yet (HAP-25's
pre-printed blank tickets, claimed later via the PWA), and a redraw always
creates brand-new assignment rows rather than updating old ones (confirmed
against `draw_service.py`) — so "freeze at INSERT time" isn't meaningful
for every row and can't be keyed off assignment creation alone.

Chosen trigger instead: `address_snapshot` freezes from the customer's
*then-current* address the first time `status` transitions away from
`"offen"` (via the existing `PATCH /api/draw-assignments/<id>` route, now
delegating to `DrawAssignmentService.update_assignment`). This is the
moment the organizer starts actually processing/shipping the item — the
same moment HAP-23's own rule uses to decide whether the PWA can apply a
change directly. Once frozen, it's write-once except via an accepted
`pending_change_request` (`DrawAssignmentService.accept_pending_change`,
which merges pending address fields into the snapshot's normalized
3-key shape and the delivery method onto the assignment directly).

## Read side

`DrawAssignment.to_dict()`'s `customer_address` field prefers
`address_snapshot` over the customer's live address once one exists — this
is the concrete, user-visible form of "shipments never go to a stale
address": the admin table always shows the frozen address, not whatever
the customer's `Customer` row currently holds, until an accepted change
updates the snapshot.

## Deferred (documented, not blocking)

- **No backfill migration** for assignments already sitting at
  `"verteilt"`/`"problem"` before this ticket shipped — they'll never
  transition out of `"offen"` again, so their `address_snapshot` stays
  NULL forever (falling back to the live customer address in `to_dict()`,
  same as before this ticket). Acceptable at this project stage (no real
  production data yet); if that changes, backfill by copying the current
  `Customer` address into `address_snapshot` for every non-`"offen"` row
  in a follow-up migration.
- No notification to the customer when their change is accepted/rejected.
- No UI history of past accept/reject decisions — only the current
  `pending_change_request`/`address_snapshot` state is visible.
