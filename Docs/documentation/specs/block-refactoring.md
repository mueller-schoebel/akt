# Specification: Block System Refactoring

**Status: ✅ Completed** — all tasks below have been implemented and verified.

This specification outlines the redesign and refactoring of the block system in the Adventskalender Tombola application.

---

## 📋 Objectives & Scope

1. **Refactored Block Model:**
   - Introduce a defined raffle period (`start_day` and `end_day`, integers 1-24) to the `Block` model.
   - Add check constraints to ensure `start_day >= 1`, `end_day <= 24`, and `start_day <= end_day`.
   - Keep the `notes` column in the database for compatibility, but deprecate its display and editing in the frontend.
2. **Assignment Constraint Validation:**
   - Enforce that any assigned item's raffle period (`[item.raffle_start_day, item.raffle_end_day]`) completely covers the block's raffle period (`[block.start_day, block.end_day]`).
   - When updating a block's period, validate that all currently assigned items are still compatible with the new block period.
3. **Structured Frontend Management:**
   - Update the `ItemManagementScreen` to render two tabs:
     - **Preise** (Manage Items, original list)
     - **Blöcke** (Manage Blocks, new view)
   - The **Blöcke** tab will present:
     - A table listing blocks showing `Name`, `Zeitraum (Starttag - Endtag)`, `Preis-Zuweisungen`.
     - Row expansion: expanding a block row will show a sub-table of items currently assigned to the block.
     - CRUD operations: Add block (via Modal with start/end day inputs), Edit block, and Delete block.

---

## 🛠️ Detailed Tasks & Status

### Phase 1: Database Migration & Backend Refactoring

- [x] **Task 1.1:** Add `start_day` and `end_day` columns to `Block` model with defaults (`1` and `24` respectively) and check constraints.
- [x] **Task 1.2:** Generate and execute a Flask-Migrate database migration. (`3ea302bec2e6_add_start_end_day_to_blocks.py`)
- [x] **Task 1.3:** Update `BlockService.create_block` and `BlockService.update_block` to validate start/end days.
- [x] **Task 1.4:** Enforce in `BlockService.update_block` that new block periods are compatible with all existing assignments.
- [x] **Task 1.5:** Update `BlockAssignmentService.validate_block_raffle_period_compatibility` to check that the block period is a subset of the item's raffle period.
- [x] **Task 1.6:** Update `DrawQueries.get_blocks_for_year` to return block start/end days.
- [x] **Task 1.7:** Integrate block period selection into the draw chunking algorithm in `DrawAlgorithmHelpers.create_chunks`.

### Phase 2: REST API Update

- [x] **Task 2.1:** Update `block_api_models.py` to include `start_day` and `end_day` in inputs/outputs.
- [x] **Task 2.2:** Update `block_routes.py` to process new parameters.

### Phase 3: Frontend View & Block Management

- [x] **Task 3.1:** Update block TypeScript definitions and service interface.
- [x] **Task 3.2:** Refactor `BlockCreationModal` to allow inputting start/end days and hide the notes textarea.
- [x] **Task 3.3:** Implement `BlockList` component with expandable sub-tables of assigned items, delete controls, and edit controls.
- [x] **Task 3.4:** Update `ItemManagementScreen` to display Tabs switching between items and blocks.

---

## 🔍 Verification Plan

### Automated Checks

- Update unit tests in `test_block_routes.py`, `test_item_service.py`, and `test_draw_algorithm.py` to verify the new constraints.
- Run `make lint` to verify code quality.

### Manual Verification

- Create blocks with specific ranges and attempt to add incompatible items.
- Edit block periods and verify incompatibility validation errors are raised.
- View structured block layout in frontend.

---

## Implicit single block per prize (`raffle_as_single_block`, AT-210)

An item has a switch `raffle_as_single_block` (default off). When on, all units
of the prize are drawn on one day, as if a block with "x of x units" existed, so nobody
has to create blocks and assign units by hand. This is about the day only, never the winner:
each unit draws its own winning number (max. 3 wins per number).

- **Draw:** `create_chunks` (via `draw_single_block.single_block_chunks`) emits
  one chunk with `quantity = item.quantity` over the item's own
  `raffle_start_day`-`raffle_end_day`. The algorithm picks the day; all units fall on that
  one day. Winners are drawn per unit under the normal win-limit rules (the same as
  for real blocks), so the units are not forced onto one winning number.
- **No `Block` row, no `block_id`:** draw assignments carry an FK to `blocks`, so
  the implicit block never leaks an id. Changing the quantity needs no extra
  step - the chunk always uses the current quantity.
- **Manual assignments:** switching the flag on removes the item's existing
  assignments (the form tells the user how many: "N Block-Zuordnungen wurden
  entfernt"). While on, adding assignments is rejected with
  `item.single_block_assignments_locked` (create, update, `POST /items/<id>/blocks`);
  the form disables the block table.
- **Wording (#61):** the switch is labelled "Alle Einheiten an einem Tag verlosen", like the
  donor switch below, so it is not mistaken for assigning units to a named block. The prize
  list shows "Alle an einem Tag" instead of "Keine Blöcke" for such prizes.
- **No admissible day:** there is no special case. As for real blocks, the
  algorithm falls back to a random day inside the chunk's range when no day
  has enough free capacity; no error is raised.
- **Not covered:** the donator XLSX import creates items with the flag off (the
  sheet has no such column); there is no item export or duplicate path.

## Implicit block per donor (`raffle_items_on_single_day`, #47)

A donor has a switch `raffle_items_on_single_day` (default off). When on, all prizes of the
donor with all their units are drawn on one day, as if one block held them all. Again this is
about the day only: each unit draws its own winning number under the normal win limits.

- **Draw:** `create_chunks` (via `draw_donator_day.donator_day_chunks`) emits one chunk per
  donor over all its items. The day comes from the intersection of the items' raffle periods.
  No `block_id` is set.
- **Precedence:** the donor switch wins over `raffle_as_single_block`. The item's own value is
  kept but has no effect; the prize form shows it as managed by the donor.
- **Per year:** donors have no year, prizes do. Each year is drawn and checked on its own.
- **No common day:** switching on, and creating, moving or editing a prize, is rejected with
  `donator.single_day_no_common_day`. To move several prizes, widen their periods first, then
  narrow them, or switch off. The draw checks again and stops with `draw.donator_no_common_day`
  before anything is stored; the error names the donors in `fields.donators`. Prizes of a drawn
  year are locked, so the message offers only switching off.
- **Manual assignments:** switching on removes the block assignments of the donor's prizes. The
  response of `PUT /donators/<id>` carries the number in `removed_block_assignments`, and
  `GET /donators/<id>` tells it beforehand in `removable_block_assignments`. If there are any, the
  user also needs `items:write` (`donator.single_day_items_permission_required`). While on,
  adding assignments is rejected with `donator.single_day_assignments_locked`. Moving a prize to
  such a donor removes its assignments too.
- **Years with a draw:** they are frozen, so switching on neither checks nor changes them. A
  forced re-draw of such a year uses the current switch and ignores stored block assignments of
  the donor's prizes while it is on.
- **Record:** `draw_result.single_day_donator_ids` holds the donors the rule applied to in that
  draw (NULL for older draws). The API returns them as `single_day_donators`, and the draw screen
  names them.
- **Locks:** switching takes `FOR UPDATE` on the donor row, and prize and block assignment writes
  take `FOR SHARE`, with a bounded wait (409 `donator.busy`). Two prize writes of the same donor
  do not exclude each other, so the check in the draw stays necessary.
- **Capacity:** there is no limit of prizes per day, as for real blocks. A very large donor
  fills one day completely, and the other prizes are spread over the remaining days. A day can
  stay empty when there are too few other prizes that may fall on it. With narrow raffle
  periods it can also stay empty although there are enough: narrow prizes are placed first and
  can use up the capacity planned for the donor's day. The donor's prizes then move to a random
  day of their common period, and nothing fills the gap they leave.
- **Not covered:** the donator XLSX import creates donors with the switch off.
