# Common Pitfalls - Response Data

## Problem

`apiService.get()` returns `response.data`, not full Axios response. Double `.data` access causes `undefined`.

### Wrong example

```typescript
const response = await apiService.get('/api/customers')
return response.data.data // TypeError
```

### Correct examples

```typescript
const response = await apiService.get('/api/customers')
return response
```

or

```typescript
const data = await apiService.get<CustomerListResponse>('/api/customers')
return data.customers
```

### Recommendation

- Keep `apiService` contract stable.
- Avoid casting across layers, use typed response generics.
