---
name: extract-variables
description: Guides moving hardcoded values (API endpoints, storage keys, constants) into centralized definition files, following the Definitions → Logic → Orchestration pattern. Use when refactoring hardcoded strings or magic numbers in frontend or backend code.
---

# extract-variables Skill

**Purpose:** Extract scattered hardcoded values (endpoints, keys, constants) into centralized definition files, following the three-layer pattern: Definitions → Logic → Orchestration.

**Scope:** Backend (`App/Backend/app/core/config/constants.py`, `App/Backend/app/core/shared/utils/api_endpoints.py`) and Frontend (`App/Frontend/src/shared/constants/`) constant extraction.

---

## When to Use This Skill

Use this skill when:

1. **Refactoring hardcoded values** scattered across services/components
2. **Normalizing constant definitions** across Frontend/Backend
3. **Migrating services** to use centralized constants instead of string literals
4. **Creating new definition files** for a feature area
5. **Promoting feature-local constants** to shared constants

---

## Core Pattern: Three Layers

### 1. Definitions Layer

Pure, immutable constants with NO business logic.

**Backend:**

```python
# app/core/config/constants.py
ITEM_NAME_MAX_LENGTH: int = 200

# app/core/shared/utils/api_endpoints.py
CUSTOMERS_LIST: str = "/api/customers"
```

**Frontend:**

```typescript
// src/shared/constants/api.ts
export const CUSTOMERS_LIST = '/api/customers' as const

// src/shared/constants/storage.ts
export const LS_KEY_USER = 'user' as const
```

### 2. Logic Layer

Services/components that USE definitions (not hardcoded strings).

**Before (Bad):**

```typescript
const response = await apiService.get('/api/customers')
const token = localStorage.getItem('access_token')
```

**After (Good):**

```typescript
import { CUSTOMERS_LIST } from '@shared/constants/api'
import { LS_KEY_ACCESS_TOKEN } from '@shared/constants/storage'

const response = await apiService.get(CUSTOMERS_LIST)
const token = localStorage.getItem(LS_KEY_ACCESS_TOKEN)
```

### 3. Orchestration Layer

Context/hooks/services coordinate definitions + logic.

```typescript
// AuthContext orchestrates using constants
import { AUTH_LOGIN, AUTH_REFRESH } from '@shared/constants/api'
import { LS_KEY_ACCESS_TOKEN } from '@shared/constants/storage'

// Uses both to manage auth state
```

---

## Extraction Workflow

### Step 1: Identify Extraction Scope

**Scan for:**

- Hardcoded strings: `/api/something`, `localStorage.getItem('key')`
- Magic numbers: field lengths, limits, timeouts
- Repeated values across 2+ files
- Business rules: status values, valid options

**Question:** "Is this value used in multiple places or likely to change?"

### Step 2: Determine Constant Type

```
API endpoint → app/core/shared/utils/api_endpoints.py (Backend) or src/shared/constants/api.ts (Frontend)
Storage key → src/shared/constants/storage.ts (Frontend only)
Config value → app/core/config/constants.py (Backend) or src/shared/constants/app.ts (Frontend)
Validation rule → src/shared/constants/validation.ts (Frontend) or feature-specific (Backend)
Business rule → app/core/config/constants.py (Backend)
Feature-local → Keep in feature module (promote if 2+ features use)
```

### Step 3: Add to Definition File

**Backend:**

```python
# app/core/config/constants.py or app/core/shared/utils/api_endpoints.py
CONSTANT_NAME: Type = value
```

**Frontend:**

```typescript
// src/shared/constants/{file}.ts
export const CONSTANT_NAME = value as const
```

### Step 4: Update All Usage Sites

**Find:** Use IDE search or grep for hardcoded value
**Replace:** Import constant and use instead

```bash
# Search for all usages
grep -r "/api/customers" App/Frontend/src/

# Replace one-by-one in each file
# OR use IDE find-and-replace
```

### Step 5: Update Barrel Exports (Frontend)

If adding new file or new export:

```typescript
// src/shared/constants/index.ts
export * from './api'
export * from './storage'
export * from './validation'
export * from './app'
```

### Step 6: Verify & Test

**Backend:**

```bash
python3 -c "from app.core.config.constants import *; from app.core.shared.utils.api_endpoints import *"
```

**Frontend:**

```bash
npm run build  # Must complete with no errors
npm run test   # Verify all tests still pass
```

---

## Common Extraction Patterns

### Pattern 1: API Endpoint Extraction

**Before:**

```typescript
// Multiple files
apiService.get('/api/customers')
apiService.post('/api/customers')
apiService.get(`/api/customers/${id}`)
```

**After:**

```typescript
// src/shared/constants/api.ts
export const CUSTOMERS_LIST = '/api/customers' as const
export const CUSTOMERS_CREATE = '/api/customers' as const
export const CUSTOMERS_RETRIEVE = (id: string | number) => `/api/customers/${id}` as const

// Usage in services
import { CUSTOMERS_LIST, CUSTOMERS_RETRIEVE } from '@shared/constants/api'
apiService.get(CUSTOMERS_LIST)
apiService.get(CUSTOMERS_RETRIEVE(customerId))
```

### Pattern 2: Storage Key Extraction

**Before:**

```typescript
// Scattered across files
localStorage.getItem('access_token')
localStorage.getItem('user')
localStorage.setItem('access_token', token)
```

**After:**

```typescript
// src/shared/constants/storage.ts
export const LS_KEY_ACCESS_TOKEN = 'access_token' as const
export const LS_KEY_USER = 'user' as const

// Usage
import { LS_KEY_ACCESS_TOKEN, LS_KEY_USER } from '@shared/constants/storage'
localStorage.getItem(LS_KEY_ACCESS_TOKEN)
localStorage.getItem(LS_KEY_USER)
```

### Pattern 3: Business Rule Extraction

**Before (Backend):**

```python
# Routes checking hardcoded values
if status not in ["offen", "verteilt", "problem"]:
    raise ValueError("Invalid status")

if len(name) > 100:
    raise ValueError("Name too long")
```

**After (Backend):**

```python
# app/core/config/constants.py
DRAW_ASSIGNMENT_STATUSES: list[str] = ["offen", "verteilt", "problem"]
DONATOR_NAME_MAX_LENGTH: int = 100

# Usage in routes
from app.core.config.constants import DRAW_ASSIGNMENT_STATUSES, DONATOR_NAME_MAX_LENGTH

if status not in DRAW_ASSIGNMENT_STATUSES:
    raise ValueError("Invalid status")

if len(name) > DONATOR_NAME_MAX_LENGTH:
    raise ValueError("Name too long")
```

---

## Checklist for Extraction

- [ ] Identified all hardcoded values in scope
- [ ] Determined correct constant type/file
- [ ] Added constants with proper naming convention
- [ ] Added type annotations (Python) or `as const` (TypeScript)
- [ ] Updated all usage sites (no hardcoded fallback)
- [ ] Imported constants in all files (not copy-pasted)
- [ ] Verified Backend: `python3 -c "from app.core.config.constants import *"`
- [ ] Verified Frontend: `npm run build` succeeds
- [ ] Updated barrel export if new file (Frontend)
- [ ] No JSDoc comments in constant files (docs in Docs/)
- [ ] Naming follows project convention
- [ ] Tests pass: `pytest` (Backend) or `npm run test` (Frontend)

---

## Naming Conventions

### Backend

**Business Rules:**

```
DOMAIN_CONCEPT = value
ITEM_NAME_MAX_LENGTH = 200
PASSWORD_MIN_LENGTH = 8
DRAW_ASSIGNMENT_STATUSES = [...]
```

**API Endpoints:**

```
DOMAIN_OPERATION = "/api/path"
CUSTOMERS_LIST = "/api/customers"
CUSTOMERS_CREATE = "/api/customers"
ITEMS_BY_DONATOR = "/api/items/donator/{id}"
```

### Frontend

**API Endpoints:**

```
DOMAIN_OPERATION = "/api/path"
AUTH_LOGIN = "/api/auth/login"
CUSTOMERS_LIST = "/api/customers"
CUSTOMERS_RETRIEVE = (id) => `/api/customers/${id}`
```

**Storage Keys:**

```
LS_KEY_CONCEPT = "key"
LS_KEY_USER = "user"
LS_KEY_ACCESS_TOKEN = "access_token"
LS_KEY_CURRENT_YEAR = "aktuelles_jahr"
```

**Configuration:**

```
CONCEPT_DESCRIPTOR = value
API_TIMEOUT_MS = 10000
DEFAULT_PAGE_SIZE = 50
```

---

## Common Mistakes to Avoid

| ❌ Mistake                                   | ✅ Correct                                        |
| -------------------------------------------- | ------------------------------------------------- |
| Leaving hardcoded values alongside constants | Replace all instances with constant               |
| Adding extensive JSDoc to constant files     | Put all docs in Docs/ folder                      |
| Unused constants                             | Remove or document why centralized                |
| Type annotation missing (Python)             | Add `: type` annotation                           |
| Missing `as const` (TypeScript strings)      | Always use `as const` for literal types           |
| Promoting to shared too early                | Start feature-local; promote when 2+ features use |
| Inconsistent naming                          | Follow project convention exactly                 |

---

## Related Documentation

- [Variable Organization Philosophy](../../../Docs/documentation/architecture/cross-cutting/variable-organization.md)
- [Adding New Definitions Guide](../../../Docs/guides/reference/adding-new-definitions.md)
- [Constants Reference](../../../Docs/documentation/ops/configuration/constants-reference.md)
- [Endpoints Reference](../../../Docs/documentation/ops/configuration/endpoints-reference.md)

---

## Verification Commands

```bash
# Backend: Verify constants import
cd App/Backend
python3 -c "from app.core.config.constants import *; from app.core.shared.utils.api_endpoints import *; print('✓ Success')"

# Frontend: Verify build succeeds
cd App/Frontend
npm run build

# Frontend: Verify tests pass
npm run test

# Search for remaining hardcoded values
grep -r "/api/" App/Frontend/src/shared/services/ | grep -v "src/shared/constants"
```
