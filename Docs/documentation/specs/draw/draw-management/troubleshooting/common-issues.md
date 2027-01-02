# Troubleshooting

## Common Issues

### Problem: "No items found for this year"

**Cause**: No items exist for the year in the database.

**Solution**:

```python
# Create items via admin UI or:
from app.services import ItemService
ItemService.create_item(
    name='Test Item',
    value=10.0,
    year=2025,
    donator_id=1
)
```

### Problem: "No winning numbers found for this year"

**Cause**: No winning numbers exist for customers.

**Solution**:

```python
from app.services import CustomerService
CustomerService.add_winning_number(customer_id=1, number=101, year=2025)
```

### Problem: "Draw already exists" (without force)

**Cause**: A draw has already been executed.

**Solution**:

```bash
# Repeat with force=true
curl -X POST http://localhost:5000/api/draws/2025 \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"force": true}'

# Or delete the old draw
```

## Debug Commands

### Check Database State

```python
# Check items for year
from app.models import Item
items = Item.query.filter_by(year=2025).all()
print(f"Items for 2025: {len(items)}")

# Check winning numbers
from app.models import WinningNumber
numbers = WinningNumber.query.filter_by(year=2025).all()
print(f"Winning numbers for 2025: {len(numbers)}")

# Check existing draws
from app.models import DrawResult
draws = DrawResult.query.filter_by(year=2025).all()
print(f"Draws for 2025: {len(draws)}")
```

### Manual Algorithm Testing

```python
from app.services.draw_algorithm import MockDrawAlgorithm

algo = MockDrawAlgorithm()
items = [{'id': 1, 'name': 'Test Item', 'value': 10.0, 'min_day': 1, 'max_day': 24}]
customers = [{'id': 1, 'first_name': 'Test', 'last_name': 'User'}]
numbers = [{'id': 1, 'number': 101, 'customer_id': 1, 'year': 2025}]

result = algo.execute_draw(items, customers, numbers, 2025)
print(result)
```
