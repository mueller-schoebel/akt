# Design: HAP-21 — Watch a Winning Number Without Login (Guest Mode)

**Date**: 2026-08-23
**Status**: Approved (self-approved under this session's autonomy authorization — see note below)
**Ticket**: HAP-21 (Story, Epic HAP-15 "Code Observation & Vault")
**Classification**: Bounded — this modifies the existing `PublicCalendarScreen` flow (built in HAP-20) rather than introducing a new subsystem; no backend change is needed since `winning_number` is already returned per open door by the HAP-20 endpoint.

**Autonomy note**: the user authorized full autonomy on design decisions for tickets after HAP-20, for this extended session, in exchange for documenting assumptions in each ticket's spec (no per-ticket chat approval). This spec is that documentation for HAP-21.

## Goal (from the ticket)

An unregistered buyer enters a winning number (numeric only, no `claim_secret`), it's added to a local "watch list" (localStorage, no account), and the door grid shows a 🎁 on any day whose drawn `winning_number` matches a watched number.

Acceptance criteria:

1. Entry requires only the winning number (no UUID secret).
2. Stored locally in `localStorage`.
3. The door grid shows a gift symbol (🎁) on days where a watched number won.

## Why no backend change

`PublicCalendarService.get_calendar` (HAP-20) already returns `winning_number` for every open door. Matching "does the customer's watched number appear as a winner on any open door" is a pure client-side computation against data the frontend already has — introducing a backend endpoint for this would be unnecessary round-tripping for a per-device, unauthenticated, no-account feature that Account Mode (HAP-22) explicitly supersedes with server-side syncing later.

## Design

### `useWatchedNumbers` hook — `App/CustomerPWA/src/hooks/useWatchedNumbers/`

A small localStorage-backed hook, one responsibility: persist and expose a de-duplicated list of watched numbers for the current org.

```typescript
interface UseWatchedNumbers {
  watchedNumbers: number[]
  addNumber: (n: number) => void
  removeNumber: (n: number) => void
}

function useWatchedNumbers(orgSlug: string, year: number): UseWatchedNumbers
```

- Storage key: `customer-pwa:watched-numbers:${orgSlug}:${year}` — scoped per org **and per year**, since the same device may watch numbers across multiple organizations' calendars (spec's "Multi-Org Support" principle, `Docs/documentation/specs/customer/customer-pwa.md` §1) and winning numbers are only unique within one org *and* one year (`WinningNumber`'s `UniqueConstraint("number", "year")` — the same number identifies a different customer/prize in a different year). This was corrected in final review after the original per-org-only key produced false-positive gift markers when a guest watched a number, then switched the year selector.
- `addNumber` validates the input is a positive integer before storing (defense against garbage in localStorage from a future direct-edit or bug) and de-duplicates.
- Reads happen once on mount (`useState(() => JSON.parse(localStorage.getItem(key) ?? '[]'))`), writes happen in an effect keyed on the array — standard localStorage-hook shape, no external dependency needed (YAGNIs a state library).

### `WatchedNumberForm` component — `App/CustomerPWA/src/screens/PublicCalendarScreen/components/WatchedNumberForm/`

A small form: a numeric `<input>` + submit button, calling `addNumber` from the hook. Lives as a sub-component of `PublicCalendarScreen` (not a top-level screen) since it has no independent route or purpose outside the calendar view. Validates the input is a plausible winning number (positive integer) client-side before calling `addNumber`; the hook re-validates as a second line of defense (belt-and-suspenders is warranted here specifically because `addNumber` is also the localStorage-write boundary — the one place a malformed value could persist).

### `PublicCalendarScreen` changes

- Renders `WatchedNumberForm` above the door grid.
- For each open door's prize, checks `watchedNumbers.includes(prize.winningNumber)` and renders `🎁` next to that prize when true (doors carry a `prizes[]` array, not a single `winningNumber`, per HAP-20's own final-review correction — an earlier draft of this spec incorrectly said `door.winningNumber`).
- No change to the existing fetch/error-handling logic from HAP-20.
- **Added in final review (not in the original design)**: a visible watched-numbers list is rendered below the form, listing every currently watched number with a remove button per entry (wired to `removeNumber`). The original design built and tested `removeNumber` but never exposed it in the UI, leaving guests with no way to see or undo what they were watching — a completeness gap closed before this branch shipped.

### i18n additions (both `de.json` and `en.json`)

- `watchlist.inputLabel`, `watchlist.inputPlaceholder`, `watchlist.addButton`, `watchlist.invalidNumber` (validation error for the client-side check).

## Testing

- `useWatchedNumbers.test.ts`: add/remove/dedupe, per-org storage key isolation (two different `orgSlug` values don't see each other's numbers), invalid input rejected.
- `WatchedNumberForm.test.tsx`: submits a valid number, calls `addNumber`; rejects non-numeric/negative input with a translated message, never calls `addNumber` for invalid input.
- `PublicCalendarScreen.test.tsx` (extended): a door whose `winningNumber` is in the watch list renders the 🎁 marker; one that isn't, doesn't.

## Out of scope

- `claim_secret`/QR authentication (HAP-22 — Account Mode).
- Server-side sync of watched numbers (only relevant once Account Mode exists).
