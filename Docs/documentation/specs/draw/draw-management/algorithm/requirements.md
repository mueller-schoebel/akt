# Algorithm Requirements

## Business Requirements

### Must-Have Constraints

1. **Equal Distribution Across 24 Days**
   - With 24 items: Each day gets exactly 1 item
   - With 48 items: Each day gets exactly 2 items
   - With fewer: Distribute as evenly as possible

2. **Respect Date-Range Constraints**
   - Items with `min_day=10, max_day=15` can only be drawn between Dec 10-15

3. **Block Items Must Be Drawn Together**
   - Items with the same `block_id` must be drawn on the same day
   - Same day only: each unit still draws its own winning number (max. 3 wins per number); a block does not mean the same winner
   - Two switches create such a block without a `Block` row, also for the same day only: `items.raffle_as_single_block` (all units of one prize) and `donators.raffle_items_on_single_day` (all units of all prizes of a donor; takes precedence). See [block-refactoring](../../../block-refactoring.md)

4. **Win Limit Per Customer**
   - Default: Maximum 3 wins per winning number
   - Configurable via `max_wins_per_customer`
   - The draw never exceeds the year's limits for double and triple winners. As many prize units as the limits permit get a number; only the remaining units are stored without a winner (winning number 0)

5. **Fair Value Distribution**
   - High-value items should be distributed evenly across the time period
   - No clustering of high-value prizes at the beginning or end

### Nice-to-Have Features

- **Seed-based Reproducibility** (for audits)
- **Optimization for Maximum Winner Diversity**
- **Logging of Constraint Violations**
- **Dry-Run Mode** (simulation without storage)

## Implementation Status

### ✅ Implemented (Scaffold)

- DrawResult Model in `app/features/tombola/draw/domain/draw_model.py`
- DrawAlgorithmInterface + MockDrawAlgorithm in `app/features/tombola/draw/domain/draw_algorithm.py`
- DrawService with DI in `app/features/tombola/draw/domain/draw_service.py`
- API Models (Schemas) in `app/features/tombola/draw/api/api_models.py`
- Routes in `app/features/tombola/draw/api/draw_routes.py`
- Namespace registration in `app/__init__.py`
- Unit Tests in `app/features/tombola/draw/domain/test_draw_service.py`
- API Tests in `app/features/tombola/draw/api/test_draw_routes.py`

### 🔲 To Be Implemented

- RealDrawAlgorithm production implementation
- Tests for RealDrawAlgorithm
- Alembic migration for `draw_result` table
- Frontend integration (React component for draw)
- Admin UI for triggering draws
- Results visualization (calendar view)
