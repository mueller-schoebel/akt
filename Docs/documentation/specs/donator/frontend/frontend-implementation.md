# Frontend Implementation

## 🎨 Frontend Implementation

### 1. TypeScript Types

**File:** `App/Frontend/src/types/donator.ts`

```typescript
export interface Donator {
  id: number
  name: string
  street?: string | null
  house_number?: string | null
  city?: string | null
  postal_code?: string | null
  phone?: string | null
  email?: string | null
  created_at: string
  updated_at: string
}

export interface DonatorFormData {
  name: string
  street?: string
  house_number?: string
  city?: string
  postal_code?: string
  phone?: string
  email?: string
}
```

**Exported from:** `src/types/index.ts`

### 2. API Service

**File:** `App/Frontend/src/services/donatorService.ts`

**Methods:**

- `getAllDonators()` - Fetch all donators
- `getDonatorById(id)` - Fetch single donator
- `createDonator(data)` - Create new donator
- `updateDonator(id, data)` - Update existing donator
- `deleteDonator(id)` - Delete donator

**Features:**

- Type-safe API calls with TypeScript generics
- Automatic JWT token inclusion (via apiService)
- Response casting for type safety
- Error handling with try-catch blocks

### 3. Components

#### DonatorList Component

**Location:** `src/screens/DonatorManagementScreen/components/DonatorList/DonatorList.tsx`

> Previously at `App/Frontend/src/components/Tabs/Donator/DonatorList.tsx` — moved to screen-based architecture

**Purpose:** Main component displaying all donators in a table

**Features:**

- ✅ Ant Design Table with sorting and pagination
- ✅ Client-side search (name, address, contact)
- ✅ Statistics cards (Total, Filtered, With Contact)
- ✅ Create/Edit modals with form validation
- ✅ Delete with confirmation dialogs
- ✅ Loading states and error handling
- ✅ German localization

**Table Columns:**

1. Name (sortable, with icon)
2. Address (street + house_number, postal_code + city)
3. Contact (phone + email when available)
4. Actions (Edit + Delete buttons)

#### DonatorForm Component

**Location:** `src/screens/DonatorManagementScreen/components/DonatorForm/DonatorForm.tsx`

> Previously at `App/Frontend/src/components/Tabs/Donator/DonatorForm.tsx` — moved to screen-based architecture

**Purpose:** Reusable form for creating and editing donators

**Form Fields:**

1. Name (required, 2-100 characters)
2. Street (required, 2-100 characters)
3. House Number (required, max 20 characters)
4. Postal Code (required, exactly 5 digits)
5. City (required, 2-100 characters)
6. Phone (optional, max 20 characters)
7. Email (optional, valid email format, max 120 characters)

**Validation:**

- Client-side: Ant Design Form rules with German error messages
- Server-side: Backend validation with detailed error responses

### 4. Integration

**Type Exports:** `src/types/index.ts`

```typescript
export * from './donator'
```

**Service Exports:** `src/services/index.ts`

```typescript
export { default as donatorService } from './donatorService'
```

**Component Exports:** `src/components/index.ts`

```typescript
export { default as DonatorList } from './Tabs/Donator/DonatorList'
export { default as DonatorForm } from './Tabs/Donator/DonatorForm'
```

### 5. Key Implementation Details

**API URL Convention:** All endpoints must use `/api/` prefix

```typescript
// ✅ Correct
await apiService.get('/api/donators')

// ❌ Incorrect
await apiService.get('/donators')
```

**Error Handling Pattern:**

```typescript
try {
  await donatorService.createDonator(data)
  message.success('Donator created successfully')
} catch (error) {
  const err = error as { response?: { data?: { error?: string } } }
  message.error(err.response?.data?.error || 'An error occurred')
}
```

**Type Safety:** All API responses are cast to TypeScript interfaces for compile-time safety.
