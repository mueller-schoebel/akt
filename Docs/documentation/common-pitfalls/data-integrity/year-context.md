# Common Pitfalls - Year Context

## Problem

Year filter missing in frontend or backend, causing cross-year data leakage.

### Frontend

```typescript
const { currentYear } = useYear()

const loadItems = useCallback(async () => {
  const response = await itemService.getAllItems(page, perPage, searchText, currentYear)
  setItems(response.items)
}, [page, perPage, searchText, currentYear])
```

### Backend

```python
query = Item.query
if year:
    query = query.filter(Item.year == year)
```

### Checklist

- [ ] Year context passed in all requests
- [ ] Year context part of query params or filter context
- [ ] Tests for year switching behavior
