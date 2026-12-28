# Using SQL Test Data (Legacy Method)

**TL;DR**: Optional method: import `testdata_2025.sql` to load pre-built test data (50 items, 30 customers, 10 donators, 3 blocks). PostgreSQL: `psql -U user -d dbname -f testdata_2025.sql`. SQLite: `sqlite3 db.db < testdata_2025.sql`. **Recommended**: use `flask seed` instead (simpler, year-configurable).

## Overview

The `testdata_2025.sql` file provides a **static SQL dump** with realistic test data for 2025:

| Entity              | Count | Notes                                             |
| ------------------- | ----- | ------------------------------------------------- |
| **Year Context**    | 1     | Pre-configured for 2025                           |
| **Donators**        | 10    | German businesses (Metzgerei, Bäckerei, etc.)     |
| **Customers**       | 30    | German names & Munich addresses                   |
| **Winning Numbers** | 100   | Distributed 1-100 among customers                 |
| **Items**           | 50    | Various prizes with date ranges                   |
| **Blocks**          | 3     | Bundled prize packages (Wellness, Gourmet, Sport) |

## Import Methods

### PostgreSQL

```bash
# Method 1: psql command
psql -U username -d adventskalender -f testdata_2025.sql

# Method 2: Inside psql session
\i /absolute/path/to/testdata_2025.sql
```

### SQLite

```bash
# Direct import
sqlite3 App/Backend/adventskalender.db < testdata_2025.sql

# Or inside sqlite3 session
.read /path/to/testdata_2025.sql
```

## Verify Import

```bash
# Connect to database
flask shell

# Check entities
>>> from app.models import Customer, Item, Block, YearContext
>>> print(f"Customers: {Customer.query.count()}")     # Should be 30
>>> print(f"Items: {Item.query.count()}")             # Should be 50
>>> print(f"Blocks: {Block.query.count()}")           # Should be 3
>>> print(f"Years: {YearContext.query.count()}")      # Should be 1
```

## Data Details

### Items with Date Ranges

Items have constraints for realistic draw scenarios:

| Range      | Purpose                      | Count |
| ---------- | ---------------------------- | ----- |
| Days 1-10  | Early prizes (Advent start)  | ~15   |
| Days 10-20 | Mid-period prizes            | ~20   |
| Days 20-24 | Late prizes (Christmas week) | ~15   |

This tests **date range constraints** in the draw algorithm.

### Block Structure

Blocks bundle items that must be drawn together:

1. **Wellness-Paket**: Wellness-Gutschein (75€) + Gesichtspflege-Set (90€)
2. **Gourmet-Abend**: Restaurant-Gutschein (100€) + Weinpaket (80€)
3. **Sport & Fitness**: Fitness-Set + Laufschuhe

Tests **block constraints** in the draw algorithm.

### Winning Numbers Distribution

100 numbers distributed across 30 customers (2-5 per customer). Tests **winner limits** with max_double_winners=10 and max_triple_winners=5.

## Troubleshooting

| Error                             | Solution                                                  |
| --------------------------------- | --------------------------------------------------------- |
| **Foreign Key Constraint Failed** | Enable foreign keys: `PRAGMA foreign_keys = ON;` (SQLite) |
| **Table does not exist**          | Run migrations first: `flask db upgrade`                  |
| **Duplicate key value**           | Data for 2025 exists; script auto-cleans before import    |

## Important Notes

- ⚠️ **Deprecated**: Prefer `flask seed` command (modern, year-configurable)
- ✅ **Old data purged**: Script automatically deletes 2025 data before import
- ✅ **Donators preserved**: Existing donators reused (not deleted)
- ⚠️ **Year-specific**: Only works for year 2025

## When to Use

| Scenario                       | Method                                        |
| ------------------------------ | --------------------------------------------- |
| Quick local testing, 2025 only | SQL dump (this file)                          |
| Multiple years, custom data    | `flask seed` command                          |
| Production seeding             | `flask seed` (explicit confirmation required) |

## References

- [Database Seeding (Modern)](seeding-testdata.md)
- [Seeding Strategy & Customization](seeding-strategy.md)
- [Database Setup Guide](database-setup.md)
