# Algorithm Integration

> **TL;DR:** DrawAlgorithm class from `draw_algorithm.py` integrated into DrawService. Tests pass (10 property-based tests). Algorithm handles date-range constraints, block assignments, duplicate-winner limits, and ensures no more than 3 wins per number. Next: update integration tests, optimize performance.

## What Changed

**New file:** `app/features/tombola/draw/domain/draw_algorithm.py`

- Input: Items with `min_day`, `max_day`, `block_assignments`
- Output: Assignments with `item_id`, `day`, `winning_number`, `block_id`, `quantity`
- Adapted from original `draw_algorithm_human.py`

**Test suite:** `app/features/tombola/draw/domain/test_draw_algorithm.py`

- 10 property-based tests (test requirements, not implementation)
- Fixed seed for reproducibility
- **All tests passing** ✅

**Service integration:** `DrawService.run_draw(year)`

- Loads items, metadata, blocks from database
- Calls `DrawAlgorithm.execute_draw(...)`
- Creates DrawResult + DrawAssignment records

## Tested Requirements

| Requirement                              | Status |
| ---------------------------------------- | ------ |
| All items assigned                       | ✅     |
| Date-range constraints honored           | ✅     |
| Block items on same day                  | ✅     |
| Max duplicate winners (N limit)          | ✅     |
| Max triple winners (M limit)             | ✅     |
| No more than 3 wins per number           | ✅     |
| Valid days only (1-24)                   | ✅     |
| Deterministic (same seed = same results) | ✅     |

## System Flow

```text
DrawService.run_draw(year)
    ↓
Load Items, YearMetadata, Blocks
    ↓
DrawAlgorithm.execute_draw(...)
    ↓
Create DrawResult + DrawAssignment records
    ↓
Persist to database
```

## Files

- **Algorithm**: `app/features/tombola/draw/domain/draw_algorithm.py`
- **Tests**: `app/features/tombola/draw/domain/test_draw_algorithm.py`
- **Service**: `app/features/tombola/draw/domain/draw_service.py` (uses algorithm)
- **Backup**: `app/features/tombola/draw/domain/draw_algorithm_old.py.bak`

## Next Steps

1. Update DrawService integration tests
2. Full E2E test with real database
3. API test via `/api/draws/{year}`
4. Performance check with large datasets

## Related Documentation

- [Algorithm Requirements](requirements.md) — Functional requirements
- [Backend Implementation](../backend/implementation.md) — Service integration
- [System Testing](../testing/testing.md) — Test strategy
- [Troubleshooting](../troubleshooting/common-issues.md) — Known issues
