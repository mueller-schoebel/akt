# Backend Operations and Best Practices

This file collects next steps, checklist items and stable backend patterns.

## Next steps

1. Add unit tests for critical service paths:
   - `tests/test_user_service.py`
   - `tests/test_auth_service.py`
2. Persist token blacklist in database, not memory, with cleanup job.
3. Implement auth enhancements:
   - email verification
   - password reset
   - 2FA
4. Add domain features:
   - prize management
   - draw system and constraints
   - sponsor management

## Best practices

### Services

- Keep service methods isolated and stateless.
- Throw explicit exceptions for business rule violations.
- Manage transactions in services (commit/rollback), not routes.

### Models

- One model per file.
- Include serialization helpers (`to_dict`).
- Keep validation close to the model but whitelisted.

### Routes

- Keep routes thin: only validation, service call, and response formatting.
- Avoid direct DB logic in routes.
- Use shared error handling patterns.
