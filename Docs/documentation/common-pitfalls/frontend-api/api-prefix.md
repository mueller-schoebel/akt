# Common Pitfalls - API Prefix

## Problem

Frontend services often forget `/api/` prefix in endpoint paths.

Symptoms:

- ERR_FAILED
- CORS blocked
- 404 Not Found

### Wrong example

```typescript
const response = await apiService.get('/items')
```

### Correct example

```typescript
const response = await apiService.get('/api/items')
```

### Checklist

- [ ] all service URLs start with `/api/`
- [ ] network request URLs contain `/api/`
- [ ] no CORS errors
- [ ] backend routes in `app/__init__.py` registered with `/api/` path
