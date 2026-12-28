# Database Schema

Principles for data model stability and correctness.

1. Domain modeling
   - Each entity represents a distinct business concept (year-tenant, donor, prize, ticket, draw).
   - Normalize to avoid redundant state, but when necessary document and justify denormalization.

2. Auditability
   - Keep history of critical operations (draw results, prize assignments, financial reports).
   - Use explicit created/updated timestamps and optionally soft-delete flags.

3. Tenant separation by year
   - All domain records are qualified by a year key.
   - Queries and constraints should prevent cross-year contamination.

4. Strong constraints
   - Use database constraints for uniqueness and referential integrity.
   - Keep simple invariant checks in the database (persistent safeguards).

5. Migrations as code
   - Schema changes are versioned and automatable.
   - Keep migrations small and reversible when possible.
