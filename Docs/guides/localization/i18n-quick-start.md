# i18n Developer Quick-Start

Get started with translations in 5 minutes.

---

## Frontend: Add a Translated String

1. **Add to both files:**
   - `src/shared/i18n/locales/de.json`: `{ "myFeature": { "title": "Mein Feature" } }`
   - `src/shared/i18n/locales/en.json`: `{ "myFeature": { "title": "My Feature" } }`

2. **Use in component:**

   ```tsx
   const { t } = useTranslation('shared')
   return <h1>{t('myFeature.title')}</h1>
   ```

3. **Test:** `npm test`

---

## Backend: Add a Translated String

1. **Mark the string:**

   ```python
   from gettext import gettext as _
   return {"error": _("Name is required")}, 400
   ```

2. **Extract & compile:**

   ```bash
   cd App/Backend
   pybabel extract -F babel.cfg -o messages.pot .
   pybabel update -i messages.pot -d translations
   # Edit translations/de/LC_MESSAGES/messages.po
   pybabel compile -d translations
   ```

3. **Test both languages:**

   ```bash
   curl -H "Accept-Language: de" http://localhost:5000/api/test
   curl -H "Accept-Language: en" http://localhost:5000/api/test
   ```

---

## Paths

```
Frontend: src/shared/i18n/locales/{de,en}.json
Backend:  App/Backend/translations/{de,en}/LC_MESSAGES/messages.{po,mo}
Config:   App/Backend/babel.cfg
```

---

## Checklist Before Commit

- [ ] All strings wrapped with `_()` (backend) or `t()` (frontend)
- [ ] Translations added to both `de.json` and `en.json` (or both `.po` files)
- [ ] Tested in both languages
- [ ] `pybabel compile` run if backend strings changed
- [ ] Tests pass

---

## Quick Patterns

| Task            | Frontend              | Backend              |
| --------------- | --------------------- | -------------------- |
| **Mark string** | Add to JSON           | Wrap with `_()`      |
| **Variables**   | Use `{{key}}` in JSON | Use `%(key)s` format |
| **Plurals**     | Separate keys         | Use `ngettext()`     |
| **Context**     | Group in JSON         | Use `pgettext()`     |

---

## Links

- [Backend Guide](./backend/i18n-marking-strings.md)
- [Frontend Guide](./frontend/i18n-setup.md)
- [Testing](../testing/i18n-integration-testing.md)
- [Troubleshooting](../../documentation/common-pitfalls/localization/i18n-troubleshooting.md)
- [Architecture](../../documentation/architecture/backend/localization/i18n-architecture.md)
