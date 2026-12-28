# Testing Philosophy & Strategy

Why we test and core testing principles.

## Test Pyramid

All tests follow the **test pyramid**: many unit tests, fewer integration tests, minimal E2E tests.

```text
        /\
       /  \      E2E Tests (5%)
      /----\     - Critical user journeys
     /      \    - Real browser
    /--------\
   /          \  Integration Tests (25%)
  /------------\ - API contracts
 /              \- Multiple components
/----------------\
    Unit Tests    (70%)
    - Functions
    - Components
```

**Why this ratio?**

- Unit tests: Fast (<100ms), catch bugs early
- Integration tests: Verify components work together (~500ms each)
- E2E tests: Expensive (5-30s each), test real scenarios only
- Faster feedback → sooner bug discovery

## Coverage Goals

| Layer                       | Backend | Frontend |
| --------------------------- | ------- | -------- |
| Overall                     | 70%+    | 70%+     |
| Critical (auth, validation) | 90%+    | 85%+     |
| Utils                       | 80%+    | 90%+     |

Tracked via pytest-cov, Vitest, and Codecov.io.

## Test Types

| Type            | Purpose                   | Examples                             |
| --------------- | ------------------------- | ------------------------------------ |
| **Unit**        | Single function/component | Email validation, button click       |
| **Integration** | Multi-component flow      | Register → Login → Access profile    |
| **Security**    | Prevent attacks           | SQL injection, XSS, token validation |
| **E2E**         | Real user journey         | Admin creates prizes → runs draw     |

## Key Principles

### Test Isolation

- Each test runs independently
- No shared state between tests
- Fresh database per test function
- Running tests in any order shouldn't change results

### One Thing Per Test

```python
# ✅ Good - one behavior
def test_email_validation_rejects_missing_at():
    assert validate_email("userexample.com") == False

# ❌ Bad - multiple behaviors
def test_registration():
    # Tests password hashing, email validation, database save, token generation
```

### Clear Failures

When a test fails, the error message must be obvious:

```python
# ✅ Good - specific assertion
assert user.username == "expected", f"Got '{user.username}'"

# ❌ Bad - unclear
assert user is not None
```

### Fast Feedback

- Unit tests: <100ms each
- Integration tests: <500ms each
- E2E tests: 5-30s each
- Run fast tests first (unit → integration → E2E)

## Testing Workflow

### When Writing Code

1. Write test first (TDD approach)
2. Watch test fail (confirms test is real)
3. Implement feature until test passes
4. Refactor while keeping tests green
5. Commit code + tests together

### Before Merging PR

- ✅ All tests pass locally and in CI
- ✅ Coverage maintained/improved (≥70%)
- ✅ No flaky tests (run multiple times)
- ✅ Security tests green

### Before Release

- ✅ All tests pass in CI/CD
- ✅ Coverage report reviewed
- ✅ E2E scenarios verified on staging
- ✅ No known flaky tests

## Related Documentation

- [Unit Testing](../../../guides/testing/fundamentals/unit-testing.md) — Write unit tests
- [Backend Integration Testing](../../../guides/testing/fundamentals/integration/backend-integration-testing.md) — API integration tests
- [Frontend Integration Testing](../../../guides/testing/fundamentals/integration/frontend-integration-testing.md) — UI component integration tests
- [E2E Testing](../../../guides/testing/fundamentals/e2e-testing.md) — Browser-based user journeys
- [Testing Best Practices](../../../guides/testing/fundamentals/testing-best-practices.md) — Conventions & debugging
- [CI/CD Testing](../../ops/devops/testing-ci-cd.md) — GitHub Actions workflows
