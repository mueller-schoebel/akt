# Full-Stack i18n Integration & CI/CD Guide

## AI TL;DR

This guide covers testing localized data-flows from backend APIs to the React frontend UI, configuring CI/CD verification pipelines, and resolving common test issues.

- GitHub Actions file: [tests.yml](../../../.github/workflows/tests.yml)

---

## Full-Stack Localization Flow

In a full-stack integration test, verify that the backend's localized response is directly mapped to the UI. The frontend should transmit the user's selected language via the `Accept-Language` header in HTTP requests:

```typescript
// In: Frontend API client request
const response = await fetch('/api/customers', {
  headers: {
    'Accept-Language': i18n.language, // e.g. 'de' or 'en'
  },
})
```

Verify this behavior by asserting that the frontend UI reflects the error message returned from the backend in the correct language.

---

## CI/CD Pipeline Checks

The CI pipeline runs automated checks to ensure all translation files are valid and compiled. Key workflows in [.github/workflows/tests.yml](../../../.github/workflows/tests.yml) check for translation health:

```yaml
- name: Verify i18n Files
  run: |
    # 1. Check Frontend JSON structure
    cd App/Frontend
    find src -name "*.json" -path "*/i18n/*" -exec jq empty {} +

    # 2. Check Backend PO syntax and duplicates
    cd ../Backend
    pybabel compile -d translations --check-for-duplicates
```

---

## Troubleshooting Common i18n Test Issues

### Issue 1: Translation Key Returned Instead of Text

- **Symptom**: Component renders `auth.login.title` instead of "Login".
- **Solution**: Check if the mock resources in `setup.ts` define that exact translation key. In unit tests, we mock the library, so missing keys in the mock configuration will return the key literally.

### Issue 2: Backend Returns Default Language Only

- **Symptom**: Backend API returns German translation regardless of request headers.
- **Solution**: Check if the locale selector is registered. Make sure [babel.py](../../../App/Backend/app/core/config/babel.py) correctly registers the localeselector with the Babel instance.

### Issue 3: `.mo` Files Missing in Tests

- **Symptom**: Pytest fails complaining translation catalog is missing or empty.
- **Solution**: Compile translations before running tests. Run `pybabel compile -d translations` in the backend directory.
