# Backend Architecture

Backend principles for maintainable, secure services.

1. Layered responsibilities
   - API layer: HTTP contract, auth and validation.
   - Service layer: business rules and use cases.
   - Data layer: persistence and migration.

2. Validation at each boundary
   - Validate input closely at controller or schema boundary.
   - Enforce domain rules before state mutation.

3. Idempotency and consistency
   - Design operations to tolerate retries without duplicates.
   - Use transactions or logical conflict checks for critical updates.

4. Dependency inversion
   - Program against interfaces for storage, email, and exports.
   - Keep business logic independent of concrete frameworks.

5. Traceability
   - Attach request IDs to logs and errors.
   - Keep audit trails for critical actions (draw, winning assignment, finance updates).
