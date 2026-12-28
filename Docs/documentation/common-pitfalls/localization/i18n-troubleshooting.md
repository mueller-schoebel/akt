# i18n Troubleshooting Guide

**Purpose:** Quick reference for diagnosing i18n issues. For detailed solutions, see implementation guides.

---

## Quick Issue Lookup

### Frontend Issues

| Symptom                                       | Likely Cause                               | Check                                    | Solution                                                   |
| --------------------------------------------- | ------------------------------------------ | ---------------------------------------- | ---------------------------------------------------------- |
| Key appears as literal text (`"common.save"`) | Key missing or namespace wrong             | `i18n.t('common.save')` in console       | [i18n-setup.md](../../../guides/localization/frontend/i18n-setup.md)    |
| Language selector doesn't change UI           | Components hardcoded or locale not updated | Check for `useTranslation()` hook        | [i18n-setup.md](../../../guides/localization/frontend/i18n-setup.md)    |
| 404 errors for JSON files in console          | JSON files in wrong location               | Verify `src/shared/i18n/locales/` exists | [i18n-setup.md](../../../guides/localization/frontend/i18n-setup.md)    |
| Tests fail with "i18n not initialized"        | Test setup missing i18n mock               | Check `src/tests/setup.ts`               | [i18n-testing.md](../../../guides/testing/i18n-integration-testing.md) |

### Backend Issues

| Symptom                        | Likely Cause                               | Check                                            | Solution                                                                   |
| ------------------------------ | ------------------------------------------ | ------------------------------------------------ | -------------------------------------------------------------------------- |
| Always responds in English     | .mo files not compiled                     | `ls -la translations/de/LC_MESSAGES/messages.mo` | [i18n-marking-strings.md](../../../guides/localization/backend/i18n-marking-strings.md) |
| New strings not translated     | .po file not updated or .mo not recompiled | Run `pybabel extract` then `compile`             | [i18n-marking-strings.md](../../../guides/localization/backend/i18n-marking-strings.md) |
| Accept-Language header ignored | Strings not marked with `_()`              | Verify `_("text")` wrapping                      | [i18n-marking-strings.md](../../../guides/localization/backend/i18n-marking-strings.md) |
| .po file syntax error          | Unmatched quotes or escape issues          | `msgfmt --check-format messages.po`              | [i18n-marking-strings.md](../../../guides/localization/backend/i18n-marking-strings.md) |

---

## Frontend Diagnostics

```typescript
// Check if i18n is initialized
console.log(i18n.language) // Should show 'de' or 'en'

// Test translation key
console.log(i18n.t('common.save')) // Should return translation, not key

// Check stored language preference
console.log(localStorage.getItem('i18nextLng'))

// Clear and reload
localStorage.removeItem('i18nextLng')
location.reload()
```

---

## Backend Diagnostics

```bash
# Check compiled translations exist
ls -la App/Backend/translations/de/LC_MESSAGES/messages.mo

# Test locale selection
python -c "
from App.Backend.app import create_app
app = create_app()
with app.test_request_context('/', headers={'Accept-Language': 'de'}):
    from App.Backend.app.config.babel import get_locale
    print(f'Locale: {get_locale()}')
"

# Validate .po file syntax
msgfmt --check-format App/Backend/translations/de/LC_MESSAGES/messages.po

# Check .po file has translations
grep -c "^msgstr" App/Backend/translations/de/LC_MESSAGES/messages.po
```

---

## Common Mistakes to Avoid

| Mistake                   | Wrong                                              | Correct                               |
| ------------------------- | -------------------------------------------------- | ------------------------------------- |
| Forgetting `_()` wrapper  | `return {"error": "Not found"}`                    | `return {"error": _("Not found")}`    |
| Wrong namespace in hook   | `useTranslation('draw')` (defined as 'drawWizard') | `useTranslation('drawWizard')`        |
| Hardcoded strings in JSX  | `<button>Save</button>`                            | `<button>{t('common.save')}</button>` |
| Not recompiling .mo files | Edit .po then use directly                         | Run `pybabel compile -d translations` |
| Empty msgstr in .po file  | `msgstr ""`                                        | Fill with actual translation          |

---

## Debug Checklist

### Frontend Setup

- [ ] `src/shared/i18n/locales/de.json` and `en.json` exist
- [ ] i18n.ts imports translation files correctly
- [ ] `useTranslation()` hook used in components
- [ ] No console errors about missing keys
- [ ] Browser can load JSON files (check DevTools Network tab)

### Backend Setup

- [ ] `Flask-Babel` imported and `init_babel(app)` called
- [ ] `.mo` files exist in `translations/de/LC_MESSAGES/` and `en/LC_MESSAGES/`
- [ ] Strings wrapped with `_("text")`
- [ ] `.po` files contain translations (not empty msgstr)
- [ ] No pybabel syntax errors in `.po` files

### Integration

- [ ] Both frontend and backend respond to language changes
- [ ] API errors are localized based on `Accept-Language` header
- [ ] Tests pass with i18n mocked (frontend) or compiled (backend)

---

## Where to Get Help

| Problem                                | Reference                                                                            |
| -------------------------------------- | ------------------------------------------------------------------------------------ |
| How to mark & extract backend strings  | [i18n-marking-strings.md](../../../guides/localization/backend/i18n-marking-strings.md)           |
| How to implement frontend translations | [i18n-setup.md](../../../guides/localization/frontend/i18n-setup.md)                              |
| How to test i18n features              | [i18n-testing.md](../../../guides/testing/i18n-integration-testing.md)                           |
| How to deploy translations             | [i18n-ci-cd.md](../../../guides/localization/i18n-ci-cd.md)                            |
| System architecture overview           | [i18n-architecture.md](../../architecture/backend/localization/i18n-architecture.md) |
| Monorepo configuration                 | [monorepo-structure.md](../../ops/configuration/monorepo-structure.md)                   |

---

**Last Updated:** May 16, 2026 | **Quick Diagnosis First, Then Reference Guides**
