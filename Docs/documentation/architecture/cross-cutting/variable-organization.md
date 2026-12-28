# Variable Organization & Constants Philosophy

## Purpose

This document explains the organizational philosophy behind centralizing variable definitions (constants, endpoints, configuration) in the AdventskalenderTombola system.

## AI TL;DR

- **Why:** Avoid hardcoded strings scattered across codebase; maintain single source of truth
- **How:** Define constants centrally → Import in features → Use in logic
- **Key Pattern:** Definitions → Logic → Orchestration (separation of concerns)
- **Backend:** `app/config/constants.py`, `app/utils/api_endpoints.py`
- **Frontend:** `src/shared/constants/` (app.ts, storage.ts, validation.ts, api.ts)

---

## The Three-Layer Approach

### 1. **Definitions Layer** (Pure Data)

Centralized constants with NO business logic:

```python
# Backend: app/config/constants.py
ADVENT_DAYS_MAX: int = 24
PASSWORD_MIN_LENGTH: int = 8
DRAW_ASSIGNMENT_STATUSES: list[str] = ["offen", "verteilt", "problem"]
```

```typescript
// Frontend: src/shared/constants/api.ts
export const AUTH_LOGIN = '/api/auth/login' as const
export const CUSTOMERS_LIST = '/api/customers' as const
```

**Benefits:**

- Single source of truth
- Version-controlled, tested, auditable
- No runtime string searches or magic values
- IDE autocomplete support

### 2. **Logic Layer** (Behavior)

Feature-specific logic that USES definitions:

```typescript
// Bad: Hardcoded string scattered
const response = await apiService.get('/api/customers')

// Good: Uses constant
import { CUSTOMERS_LIST } from '@shared/constants/api'
const response = await apiService.get(CUSTOMERS_LIST)
```

**Benefit:** If endpoint changes, update ONE place; logic automatically correct.

### 3. **Orchestration Layer** (Coordination)

Context/hooks/services that coordinate definitions + logic:

```typescript
// AuthContext: Orchestrates auth flow using constants
import { AUTH_LOGIN, AUTH_REFRESH } from '@shared/constants/api'
import { LS_KEY_ACCESS_TOKEN } from '@shared/constants/storage'

// Uses constants to maintain auth state
```

---

## Colocated-First Strategy

### Rule 1: Start Local

Define constants in feature-specific files first (close to usage).

### Rule 2: Extract to Shared When Needed

Promote to `src/shared/constants/` when 2+ features use the same value.

### Rule 3: Document Promotion

When a constant moves from feature → shared, update relevant imports.

---

## Organization by Type

### Configuration Constants

- **Where:** `app/config/constants.py` (Backend) | `src/shared/constants/app.ts` (Frontend)
- **What:** APP_NAME, API_TIMEOUT_MS, DEFAULT_PAGE_SIZE
- **Scope:** Global, used across multiple domains

### API Endpoints

- **Where:** `app/utils/api_endpoints.py` (Backend) | `src/shared/constants/api.ts` (Frontend)
- **What:** Request paths (/api/customers, /api/auth/login, etc.)
- **Pattern:** Organized by resource + HTTP method groupings

### Storage Keys

- **Where:** `src/shared/constants/storage.ts` (Frontend only)
- **What:** localStorage key names (LS_KEY_USER, LS_KEY_ACCESS_TOKEN)
- **Scope:** Centralized to prevent key mismatches

### Validation Constants

- **Where:** `src/shared/constants/validation.ts` (Frontend) | Feature-specific (Backend)
- **What:** Regex patterns, field length constraints, password rules
- **Scope:** Shared across validation services

### Business Rule Definitions

- **Where:** `app/config/constants.py` (Backend)
- **What:** Field constraints (ITEM_NAME_MAX_LENGTH), valid statuses, pagination defaults
- **Scope:** Domain-specific rules enforced by backend

---

## Migration Path (From Previous State)

**Before:**

```typescript
// Hardcoded endpoint scattered in service
apiService.get('/api/customers')
localStorage.getItem('access_token')
```

**After:**

```typescript
// Import from centralized constants
import { CUSTOMERS_LIST } from '@shared/constants/api'
import { LS_KEY_ACCESS_TOKEN } from '@shared/constants/storage'
apiService.get(CUSTOMERS_LIST)
localStorage.getItem(LS_KEY_ACCESS_TOKEN)
```

---

## No Documentation in Code Folders

This philosophy extends to documentation placement:

- ❌ **NOT:** Code files with extensive JSDoc comments
- ✅ **YES:** Code files with minimal module docstrings
- ✅ **YES:** Detailed docs in `Docs/` folders (this location)

Reason: Keep code folders clean; separate concerns of implementation and documentation.

---

## Related Documents

- [Adding New Definitions](../../../guides/reference/adding-new-definitions.md)
- [API Endpoints Reference](../../ops/configuration/endpoints-reference.md)
- [Constants Reference](../../ops/configuration/constants-reference.md)
