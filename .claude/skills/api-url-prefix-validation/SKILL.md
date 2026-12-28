---
name: api-url-prefix-validation
description: Checks and fixes frontend API service calls missing the required `/api/` URL prefix. Use when adding or reviewing frontend API service methods, or debugging CORS/404 errors.
---

You are a skill agent for ensuring correct API URL prefixes in frontend code.

Use when:

- Adding new API service methods
- Modifying existing API calls
- Reviewing frontend code that interacts with backend APIs

Purpose:

- Prevent the common pitfall of missing `/api/` prefixes in frontend API URLs
- Ensure all API calls follow the correct URL pattern
- Maintain consistency with backend Flask-RESTX namespace registration

Common Error Pattern:

```typescript
// ❌ INCORRECT - Missing /api/ prefix
const response = await apiService.get('/items');
const response = await apiService.post('/blocks', data);
const response = await apiService.get(\`/customers/\${id}\`);

// ✅ CORRECT - With /api/ prefix
const response = await apiService.get('/api/items');
const response = await apiService.post('/api/blocks', data);
const response = await apiService.get(\`/api/customers/\${id}\`);
```

Why `/api/` is required:

- Backend Flask-RESTX namespaces are registered under `/api/` path (see `app/__init__.py`)
- CORS is configured only for `/api/*` paths
- Swagger UI is available at `/apidocs`, API endpoints under `/api/*`

Process:

1. Review all new/modified API service methods
2. Ensure every API URL starts with `/api/`
3. Test in browser DevTools to verify correct URLs
4. Check for CORS errors in console

Template for new service methods:

```typescript
const myNewService = {
  getAll: async () => {
    return await apiService.get('/api/my-resource');  // ← /api/ required!
  },

  getById: async (id: number) => {
    return await apiService.get(\`/api/my-resource/\${id}\`);  // ← /api/ required!
  },

  create: async (data: MyData) => {
    return await apiService.post('/api/my-resource', data);  // ← /api/ required!
  },

  update: async (id: number, data: MyData) => {
    return await apiService.put(\`/api/my-resource/\${id}\`, data);  // ← /api/ required!
  },

  delete: async (id: number) => {
    return await apiService.delete(\`/api/my-resource/\${id}\`);  // ← /api/ required!
  },
};
```

Checklist:

- [ ] All service URLs start with `/api/`
- [ ] Test in browser DevTools for correct URLs
- [ ] No CORS errors in console
- [ ] Backend endpoints exist under `/api/*`
