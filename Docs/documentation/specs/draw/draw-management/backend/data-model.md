# Data Model

Draw results are stored relationally across two tables: `draw_result` (one row per executed draw) and `draw_assignments` (one row per individual prize assignment within that draw). The assignments are not stored as a JSON blob — the nested JSON shown below is assembled on read by `DrawResult.to_dict()`.

## DrawResult Table

```sql
CREATE TABLE draw_result (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    draw_at DATETIME NOT NULL,
    total_items INTEGER NOT NULL DEFAULT 0,
    total_assigned INTEGER NOT NULL DEFAULT 0,
    superseded_at DATETIME,  -- NULL = current draw of the year
    single_day_donator_ids JSON,  -- NULL = not recorded (older draws)
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

CREATE INDEX ix_draw_result_year ON draw_result(year);
```

**Note on `superseded_at`:** A re-draw (`force=true`) does not delete the year's earlier draw. It stores a new `draw_result` row and sets `superseded_at` on the older ones in the same transaction. Customer-facing reads, notifications, sheets, dashboards and the open-prize check of the retention run use only the current draw: the newest unmarked draw of the year (helpers in `draw_supersession.py`; do not check `superseded_at` directly). Superseded draws stay available as history (`GET /api/draws/<year>/all`, `GET /api/draws/id/<id>`), and privacy clean-ups and year locks still cover them. New queries on `draw_assignments` must restrict to the current draw unless they need the history.

**Note on `single_day_donator_ids`:** The ids of the donors whose prizes this draw put on one day (`donators.raffle_items_on_single_day`). The switch can change later; this list does not. `to_dict()` returns it as `single_day_donators` with the current names.

## DrawAssignment Table

```sql
CREATE TABLE draw_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    draw_result_id INTEGER NOT NULL REFERENCES draw_result(id) ON DELETE CASCADE,
    item_id INTEGER NOT NULL REFERENCES items(id),
    draw_date DATE NOT NULL,
    winning_number INTEGER,
    block_id INTEGER REFERENCES blocks(id),  -- nullable; see note below
    quantity INTEGER NOT NULL DEFAULT 1,
    notes TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'offen',
    delivery_method VARCHAR(100) NOT NULL DEFAULT 'Versand',
    created_at DATETIME NOT NULL
);

CREATE INDEX ix_draw_assignments_draw_result_id ON draw_assignments(draw_result_id);
CREATE INDEX ix_draw_assignments_item_id ON draw_assignments(item_id);
CREATE INDEX ix_draw_assignments_draw_date ON draw_assignments(draw_date);
CREATE INDEX ix_draw_assignments_winning_number ON draw_assignments(winning_number);
```

**Note on `block_id`:** A `Block` only matters during the draw — it forces the items in it to be drawn together on the same day. `block_id` on `DrawAssignment` is a snapshot of that grouping taken at draw time; once the draw is done, the block assignment is no longer meaningful. When a `Block` is deleted, `BlockService.delete_block` sets `block_id` to `NULL` on any referencing assignments rather than blocking the deletion or preserving the link — the historical assignment (item, winner, day) stays intact either way.

## API Output: `DrawResult.to_dict()`

`GET` endpoints for draw results return the DB rows reshaped into a nested JSON structure for API compatibility:

```json
{
  "id": 3,
  "year": 2025,
  "draw_at": "2025-11-24T10:30:00.123456",
  "results": {
    "year": 2025,
    "draw_at": "2025-11-24T10:30:00.123456",
    "total_items": 48,
    "total_assignments": 48,
    "assignments": [
      {
        "id": 101,
        "day": 1,
        "winning_number": 101,
        "customer_id": 42,
        "customer_name": "Max Mustermann",
        "customer_address": "Musterstraße 1, 12345 Musterstadt",
        "item_id": 7,
        "item_name": "Wellness-Gutschein",
        "item_value": 50.0,
        "block_id": null,
        "notes": null,
        "status": "offen",
        "delivery_method": "Versand"
      }
      // ... more assignments
    ],
    "statistics": {
      "items_assigned": 48,
      "items_unassigned": 0,
      "unique_winners": 30,
      "days_with_draws": 24
    }
  },
  "superseded_at": null,
  "single_day_donators": [{ "id": 5, "name": "Bäckerei Mustermann" }],
  "created_at": "2025-11-24T10:30:00.123456",
  "updated_at": "2025-11-24T10:30:00.123456"
}
```

### Field Descriptions

- `year`: The tombola year for this draw
- `draw_at`: ISO timestamp when the draw was executed
- `total_items`: Total number of items available for distribution
- `total_assignments`: Number of successful item assignments
- `assignments`: Array of individual prize assignments (each row from `draw_assignments`)
  - `block_id`: The block this item was drawn together with, if any — draw-time-only, may be `null` if the item wasn't in a block or the block was later deleted
  - `status`: Assignment status (`offen`, `verteilt`, `problem`)
  - `delivery_method`: How the prize is delivered (`Versand`, `Abholung`, or custom)
- `statistics`: Summary statistics of the draw results
