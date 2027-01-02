# Offline Use of the Admin Frontend — Concept (Spike)

**Date:** 2027-01-02
**Issue:** #39 (AT-288), epic #38 (AT-284)
**Status:** Proposal, waiting for the decisions in [Open decisions](#open-decisions)
**Code state:** `origin/dev` at `b68f572`

## Recommendation

**Build smaller than the epic asks.** Offline, the app only *records new prizes as drafts* on a small
capture page. Back online, the user checks each draft in the normal item form and saves it. There is no
offline editing, no local copy of server data and no background sync.

- This covers the one use case the epic names: entering items in a basement without network.
- Nothing on the server can be overwritten, so the conflict rules of the epic ("backend wins", export of
  discarded changes) have nothing left to resolve.
- The first version needs no backend change and no migration.

**Not building it at all** is a fair alternative if the basement case happens once or twice a year: a note
on the phone costs nothing. The repository holds no usage data for this case, only the example in #38.

**Full offline editing with sync is not recommended.** It needs versioning, idempotency, cached personal
data and an offline login state, for a case nobody has described yet.

The maintainer commented on #38 (2026-12-29) to build directly, without a separate investigation step. This
document therefore stays short, and story 1 below can start once the decisions are made.

## What the code does today

| Fact | Where | Consequence |
| --- | --- | --- |
| The service worker never caches HTML or `/api/*`; a failed navigation shows the static `offline.html` | `App/Frontend/src/shared/pwa/serviceWorker/` | Starting or reloading the app offline is impossible. Only an already open tab keeps running |
| `theme-init.js` and `runtime-config.js` are not precached | `vite-plugins/serviceWorker.ts`, `index.html` | Starting the whole app offline needs more than caching `index.html` |
| The access token (15 min) lives in memory; refresh needs the network | `tokenStoreService.ts`, `config.py` | After an offline start there is no session. `AuthContext` then shows the login |
| A refresh that fails on the network does not end a running session | `isSessionDead` in `tokenRefresh.ts` | An open tab survives a network gap |
| The refresh token lasts 7 days, a session at most 30 | `config.py`, `constants.py` | Drafts can outlive the session and must survive a new login |
| `ItemForm` loads all donors and up to 100 blocks when it opens | `useItemForm.ts` | The existing form does not work offline |
| Donor records contain address, phone, email and notes; `GET /items` embeds the whole donor | `Donator.to_dict`, `item_routes.py` | Caching API responses puts contact data on the device |
| `PUT /items/<id>` has no version check; the form sends all fields, and `block_assignments: []` deletes assignments | `item_service.py`, `useItemForm.ts` | A late offline edit would silently overwrite newer data |
| `POST /items` has no idempotency key, and item names are not unique | `item_routes.py`, `item_model.py` | A blind retry after a lost response creates a duplicate |
| Item writes fail once the year has a draw | `item.locked_after_draw` | A draft can become impossible to save |

Two premises of the tickets do not match the code:

- **"Encrypted donor data", "customer decryption":** donor and customer fields are ordinary columns without
  encryption in the application (`membership/donator/domain/models.py`, `membership/customer/domain/models.py`).
  Only the ticket claim secret is encrypted. Offline access would not fail on a key; it is a privacy question.
- **Excel import as a substitute:** it is off by default, reads only a sheet named `2026`, always creates new
  donors and saves row by row. It is not a ready fallback for offline capture.

## Allowed actions

| Action | Offline | Reason |
| --- | --- | --- |
| Record a new prize | **Yes, as a draft** | The named use case; a draft cannot overwrite anything |
| Change or delete own unsaved drafts | **Yes** | Local only |
| Note a donor name on the draft | **Yes, as free text** | Matched to a real donor later, online |
| Edit or delete existing prizes, assign blocks | No | Needs cached data and conflict handling |
| Create or edit donors | No | Contact data; the name on the draft is enough |
| Customers, winning numbers | No | Personal data, and number assignment needs the server |
| Draw | No | Must run on the server under the year lock |
| Reports, exports, settings, users | No | Need current data or admin rights |

## Design

### Capture page

A second, small HTML entry of the frontend build replaces `offline.html` as the fallback for failed
navigations. It is precached, has no login, calls no API and is not the full app. It offers the draft form
and the drafts that match the stored `context` (below), never those of another user. The online app links to it as well, so there is one capture form.

The alternatives:

| Variant | Works after the phone closed the tab | Effort | Drawback |
| --- | --- | --- | --- |
| A: offline mode in the open item form | No | S to M | Phones discard background tabs; the user then only sees "Keine Verbindung" |
| **B: separate capture page** | **Yes** | **M** | A second form with few fields |
| C: whole app starts offline | Yes | L | Needs an offline login state and every screen must handle missing data |

### Data model (IndexedDB, one database per origin)

`drafts`:

| Field | Notes |
| --- | --- |
| `id` | UUID created on the device |
| `organization_id`, `user_id`, `year` | Frozen when the draft is created |
| `name`, `quantity`, `unit_price`, `notes` | Limits as in `item_create`; `name` is the only mandatory field |
| `donator_name` | Free text, optional, at most 100 characters |
| `created_at`, `state` | `state` is `open` or `unclear` (see [Saving](#saving)) |

`context` holds one record: `organization_id`, `user_id` and `year` of the last online session. It contains
no name, email or token, is written only for users with `items:write`, stays when a session expires and is deleted on logout. Without it the page says "log in once with a connection first" and records nothing.
The raffle period is not asked for; the item form fills in days 1 to 24 as today.

### Organization and year

- A draft belongs to the organization, user and year it was recorded under. Changing the year later does not
  move it. The page shows the year so a wrong one is noticed.
- The online app offers only drafts whose organization *and* user match the login. For others it shows
  a count without content. It never offers to move a draft to another organization.
- Super admins have no organization and get no context. Demo organizations are excluded, because their
  login is shared.

### Saving

1. The app is online and the user is logged in. A hint shows "n drafts from offline capture".
   `navigator.onLine` (`useOnlineStatus`) is only a hint; a real request decides.
2. The user opens a draft. The normal item form appears, prefilled. A donor is preselected only if exactly
   one name matches; otherwise the user picks or creates one. The app also lists the year's items with the same name.
3. The draft is set to `unclear` *before* the existing `POST /items` is sent, so a closed page cannot hide a saved prize. On 201 it is deleted.
4. On a 4xx the server saved nothing: the draft returns to `open` and the translated message is shown.
5. On a 5xx, timeout, lost connection or closed page it stays `unclear`, because the item may have been
   committed. Before the next attempt the app asks whether the prize is already among the items with that name.

Saving runs in the page, not in the service worker, because the worker has no access token.
The user needs `items:write`, `donors:read` to choose a donor and `donors:write` to create one, as in the online form.

**This differs from #38**, which asks for a sync as soon as the device is online. Here a person confirms each
draft. That step also fills in what the basement note lacks, such as the real donor.

### Conflicts

| Situation | Behaviour |
| --- | --- |
| Year was drawn in the meantime (`item.locked_after_draw`) | Draft stays, message, export or delete |
| Donor deleted or renamed | No preselection, user picks one |
| Same prize entered by two people | Not detected automatically; the review step shows existing items with the same name |
| Permission removed (403) | Draft stays, message, export or delete |
| Access token expired | The existing interceptor refreshes it on the 401. If the session is over too, the draft stays until the next login |

**Version or timestamp?** Creating drafts needs neither. If offline editing is ever built, use an integer
`version` column with `If-Match`, not `updated_at`: adding or removing a block assignment through its own
endpoint does not change `items.updated_at`, so a timestamp check would miss those changes.

### Export

Every draft list has an export button, usable offline. The CSV (UTF-8 with BOM, `;`) has the columns
`created_at; year; name; quantity; unit_price; donator_name; notes`. Cells that start with `=`, `+`, `-` or `@`
are escaped so a spreadsheet does not run them as formulas. JSON and the backend version from #38 are left
out: no server data is discarded. A later import is not planned.

## Security and privacy

**Stored on the device:** prize data, an optional donor name, notes, and the ids in `context`. Donor
names are personal data: the [PII inventory](../../../ops/security/pii-inventory/README.md) treats all
donors as persons (D7), and notes may contain anything (D13). Addresses, phone numbers, emails, customers and
tokens are never stored.

| Risk | Measure | What remains |
| --- | --- | --- |
| Lost or shared device | Little data; the page asks to keep contact data out of notes; device lock | Whoever unlocks the phone can read the drafts |
| Script injection in the app | Existing CSP (`script-src 'self'`) | Injected code could read drafts, as it could read API data |
| Logout | Warns about open drafts, offers the export, then deletes the user's drafts and the context | Drafts of other users on the device, until they expire |
| Session expires without logout | Drafts are kept on purpose | They stay until saved, deleted or expired |
| Forgotten drafts | Deleted 30 days after creation, with a warning from day 23 | Deletion only happens when the app or page is opened |
| Retention and deletion requests | Expiry as above | `flask apply-retention` cannot reach devices; the controller must know this |

**Encrypted IndexedDB is not recommended.** The page works without a login, so the key would have to lie on the
same device. That protects neither against an unlocked phone nor against injected code. A PIN would help, but
a forgotten PIN loses the drafts, which is too much for a list of prizes.

Browsers may delete local data, so the page calls `navigator.storage.persist()` and says that drafts exist only on this device.
On iPhones, Safari [deletes script storage after 7 days](https://webkit.org/tracking-prevention/) without use; home screen apps are exempt but have their own storage. iPhone users must install the app and use only that; test this on a real device.
The kill switch (`sw-kill.js`) deletes only caches, so drafts survive it.

This section is a technical view, not a legal assessment.

## Backend changes

| Change from #39 | First version | When it becomes necessary |
| --- | --- | --- |
| Idempotency key | No, a person resolves `unclear` drafts | Automatic saving: `client_ref` (UUID, unique, nullable) on `items`, a migration for every `org_*` schema. Look it up *before* the draw check, or a repeat after the draw reports an error for a saved prize |
| Version fields | No | Offline editing |
| Batch endpoint | No | Not foreseeable: dozens of drafts can be sent one by one, and each needs its own error |

## Follow-up stories (proposed, not created)

Sizes are relative: S is one small pull request, M one normal one, L several.

| # | Story | Areas | Size | Depends on |
| --- | --- | --- | --- | --- |
| 1 | Capture page with drafts, context, export and expiry; replaces `offline.html` | New build entry, `sw.ts`, `swStrategy.ts`, service worker plugin, IndexedDB module, `AuthContext`/`YearContext` (write `context`), locale files | M | Decisions |
| 2 | Review drafts online, save through the item form, logout warning | `ItemForm` (initial values), `ItemManagementScreen`, `AuthContext` | M | 1 |
| 3 | Browser test with an active service worker, checks on Android and iPhone, user guide, update `admin-pwa.md` and PII inventory | Playwright (currently blocks service workers), docs | S | 2 |
| 4 | Optional: automatic saving with `client_ref` | `items` model, org migration, item service | M | 2, proven need |

Stories 1 and 2 should be released together: drafts without a way to save them help nobody.
For comparison, the full epic (editing, versions, cached donors, whole app offline) is at least
L + L + M on top of stories 1 to 3.

**Stop rule:** if nobody uses drafts during one season, remove the page and go back to `offline.html`.

## Open decisions

1. **Scope:** is it enough to record new prizes as drafts that a person checks and saves online, instead of the automatic sync in #38? *Recommended: yes.*
2. **Donor list on the device:** may donor names be cached for selection? *Recommended: no, type the name.*
3. **Start without network:** must capture work after the phone closed the app?
   *Recommended: yes, through the capture page (variant B).*
