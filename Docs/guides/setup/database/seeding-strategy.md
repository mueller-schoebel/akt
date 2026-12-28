# Seeding Strategy & Customization

**TL;DR**: Seeding follows Flask best practices with modular functions and dependency-aware order (clear → admin → year → donators → items → blocks → customers → winning numbers). Modify `App/Backend/seed.py` to customize seeded data.

## Architecture

The seeding module uses Flask best practices:

- **Modular Functions**: Each entity type has isolated seeding function
- **Transaction Safety**: db.session with proper commit/rollback
- **Realistic Data**: German names, addresses, realistic distributions
- **Referential Integrity**: Respects all foreign keys
- **Year-based Multi-tenancy**: All entities linked to year_context

## Seeding Order (Critical)

Data must be seeded in this exact order to respect dependencies:

```text
1. Clear database (reverse FK order)
   ├─ Clear winning_numbers
   ├─ Clear customers
   ├─ Clear blocks
   ├─ Clear items
   ├─ Clear donators
   ├─ Clear year_context
   └─ Clear admin user

2. Create admin user (independent)

3. Create year context (independent, needed by others)

4. Create donators (independent, referenced by items)

5. Create items (depends on: donators, year)
   └─ Distributes across categories (early, mid, late, standard)

6. Create blocks (depends on: items)
   └─ Groups items into packages

7. Create customers (depends on: year)
   └─ Adds addresses, email, phone

8. Create winning numbers (depends on: customers, year)
   └─ Distributes 100 numbers across customers
```

Violating this order causes **foreign key constraint failures**.

## Customizing Seeded Data

### Edit Data Values

Modify `App/Backend/seed.py`:

```python
def seed_donators(year_context):
    """Customize donator list here"""
    donators_data = [
        {
            'name': 'Your Business Name',
            'email': 'contact@business.example',
            'phone': '+49 123 456789'
        },
        # Add more donators...
    ]
    # ... rest of function
```

### Modify Prize Categories

The seeding function distributes items across date categories:

```python
early_prizes = items[:5]      # Available days 1-10
mid_prizes = items[5:15]      # Available days 10-20
late_prizes = items[15:20]    # Available days 20-24
```

Change these slices to adjust distribution.

### Add New Entity Types

1. **Create seeding function** in `seed.py`:

   ```python
   def seed_custom_entity(year_context):
       """Seed your new entity"""
       entities = [...]
       db.session.add_all(entities)
       db.session.commit()
   ```

2. **Call in seed_command()** at correct position:

   ```python
   def seed_command(year, clear):
       # ... existing code ...
       seed_custom_entity(year_context)
   ```

3. **Update documentation** with entity count

## Security Considerations

- **The `ADMIN_PASSWORD` value in `.env.example`** is **public test knowledge**
  - Always change immediately in production
  - Run: `flask shell` → Create new admin with strong password
- **Seeded donator/customer data** is fictional
  - Safe for development/testing
  - Do NOT use in production scenarios

- **Database state after seeding**
  - All entities created in single year context
  - Foreign keys verified at creation time
  - No orphaned data

## Debugging Seeding Issues

### Common Errors

**Foreign key constraint failed**

```bash
flask seed --clear        # Clear with reverse FK order
flask seed --force        # Re-seed
```

**Check entity counts**

```bash
flask shell
>>> from app.models import Donator, Item, Block, Customer
>>> print(f"Donators: {Donator.query.count()}, Items: {Item.query.count()}")
```

## References

- [Flask CLI Best Practices](https://flask.palletsprojects.com/en/latest/cli/)
- [Database Setup Guide](database-setup.md)
- [Seeding Test Data](seeding-testdata.md)
-
