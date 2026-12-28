# Customer Address Field Update (Spec)

This specification defines the migration of customer addresses from a single free-text column to structured fields.

## Goals

- Avoid unreliable free-text address parsing.
- Enable filtering, sorting and validation by city and postal code.
- Keep data migration safe and backwards-compatible.

## Acceptance Criteria

1. Schema has fields:
   - `street` VARCHAR(200)
   - `city` VARCHAR(100)
   - `postal_code` VARCHAR(20)
   - `address` removed
2. Customer API can accept and return structured address fields.
3. Existing customers are migrated so no data is lost.
4. Legacy `address` field data is preserved or logged for manual intervention.
5. UI and API tests cover create/update/restore flows.

## Implementation

### Backend model

- `app/features/membership/customer/domain/models.py`:
  - add `street`, `city`, `postal_code` (nullable)
  - remove `address`

### Service behavior

- `CustomerService.create_customer(...)` accepts structured address inputs and landmarks:
  - `street`, `city`, `postal_code` default to None.
- `CustomerService.update_customer(...)` merges and validates fields.

### API contract

- `customer_create` model in `app/features/membership/customer/api/routes.py`:
  - include optional `street`, `city`, `postal_code`.

- `customer_response` model includes same fields.

### Migration

- Migration script `6ac58a806583_split_address_into_street_city_postal_code.py`,
