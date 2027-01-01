# Customer Frontend - Types

This document contains type definitions for customer frontend feature.

## Customer Interface

```typescript
export interface Customer {
  id: number
  first_name: string
  last_name: string
  street: string | null
  city: string | null
  postal_code: string | null
  notes: string | null
  data_origin: 'organizer' | 'customer' | null // who created the customer (#176); null = unknown
  created_at: string
  updated_at: string
  winning_numbers: WinningNumber[]
}
```

## WinningNumber Interface

```typescript
export interface WinningNumber {
  id: number
  customer_id: number
  number: number
  year: number
  created_at: string
  late_claimed_at: string | null // claimed in the PWA after the year's draw (#85)
}
```

## Form Data Interfaces

```typescript
export interface CustomerFormData {
  first_name: string
  last_name: string
  street?: string
  city?: string
  postal_code?: string
  notes?: string
}

export interface WinningNumberFormData {
  number: number
  year: number
}
```

## API Response Interface

```typescript
export interface CustomerListResponse {
  customers: Customer[]
  total: number
  page: number
  per_page: number
  total_pages: number
}
```
