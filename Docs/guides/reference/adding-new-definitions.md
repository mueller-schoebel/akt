# Adding New Definitions

Guide for adding new constants to Backend or Frontend.

**For detailed patterns, see:** [Extract Variables Skill](../../../.github/agents/skills/i18n/extract-variables.skill.md)

---

## When to Add

Add a constant when:

- Hardcoded string/value appears in code
- Same value used in 2+ files
- Business rule that could change (status, field limit)
- Configuration value that needs tracking

---

## Backend: Quick Workflow

### 1. Choose File

- Business rule → `app/config/constants.py`
- API endpoint → `app/utils/api_endpoints.py`

### 2. Add Constant

```python
# Business rule with type annotation
FEATURED_ITEMS_LIMIT: int = 5

# API endpoint
ITEMS_FEATURED: str = "/api/items/featured"
```

### 3. Use in Code

```python
from app.config.constants import FEATURED_ITEMS_LIMIT

@item_ns.route("/featured")
def get_featured():
    items = db.session.query(Item).limit(FEATURED_ITEMS_LIMIT)
```

### 4. Verify

```bash
cd App/Backend
python3 -c "from app.config.constants import *; from app.utils.api_endpoints import *; print('✓')"
```

---

## Frontend: Quick Workflow

### 1. Choose File

- API endpoints → `src/shared/constants/api.ts`
- Storage keys → `src/shared/constants/storage.ts`
- Config values → `src/shared/constants/app.ts`
- Validation → `src/shared/constants/validation.ts`
- Feature-specific → `src/features/{feature}/constants.ts`

### 2. Add Constant

```typescript
// Simple endpoint
export const ITEMS_FEATURED = '/api/items/featured' as const

// With parameters
export const ITEMS_BY_RATING = (min: number) => `/api/items?rating=${min}` as const

// Storage key
export const LS_KEY_FEATURED = 'featured_items' as const
```

### 3. Update Barrel Export (if new file)

```typescript
// src/shared/constants/index.ts
export * from './api'
export * from './storage'
```

### 4. Use in Service

```typescript
import { ITEMS_FEATURED, LS_KEY_FEATURED } from '@shared/constants'

const featured = await apiService.get(ITEMS_FEATURED)
localStorage.setItem(LS_KEY_FEATURED, JSON.stringify(featured))
```

### 5. Verify

```bash
cd App/Frontend
npm run build  # Must succeed
npm run test   # Tests pass
```

---

## Naming Convention

**Backend:**

- Business rules: `DOMAIN_CONCEPT` (e.g., `ITEM_QUANTITY_MIN`)
- Endpoints: `DOMAIN_OPERATION` (e.g., `CUSTOMERS_LIST`)

**Frontend:**

- Endpoints: `DOMAIN_OPERATION` (e.g., `AUTH_LOGIN`)
- Storage: `LS_KEY_CONCEPT` (e.g., `LS_KEY_USER`)
- Config: `CONCEPT_DESCRIPTOR` (e.g., `API_TIMEOUT_MS`)

---

## Shared vs Feature-Local

**Start feature-local** in `src/features/{feature}/constants.ts` if it's only used by one feature.

**Promote to shared** (`src/shared/constants/`) when:

- 2+ features use the same value
- Other developers request access
- It's a system-wide configuration

---

## Checklist

- [ ] Added to correct file (not scattered)
- [ ] Follows naming convention
- [ ] Imported where used (not hardcoded)
- [ ] Backend imports verify successfully
- [ ] Frontend build succeeds
- [ ] No docs in code (docs go in Docs/)
- [ ] Tests pass

---

## Common Mistakes

| ❌ Mistake                        | ✅ Fix                                    |
| --------------------------------- | ----------------------------------------- |
| Defining locally, never shared    | Start small; promote when 2+ features use |
| Leaving hardcoded values          | Search for all usages; replace each       |
| Adding JSDoc to constant files    | Put docs in Docs/ folder instead          |
| Missing `as const` in TypeScript  | Use for all string/number literals        |
| Missing type annotation in Python | Add `: type` after constant name          |

---

## See Also

- [Variable Organization Philosophy](../../documentation/architecture/cross-cutting/variable-organization.md)
- [Constants Reference](../../documentation/ops/configuration/constants-reference.md)
- [Extract Variables Skill](../../../.github/agents/skills/i18n/extract-variables.skill.md) - Detailed patterns & examples
