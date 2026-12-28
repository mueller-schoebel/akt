# Full-Stack i18n Architecture

**Purpose:** Understand how the application's internationalization system is designed for both frontend and backend, including how languages are detected, selected, and applied across the stack.

---

## System Overview

The AdventskalenderTombola application implements i18n across frontend (React + i18next) and backend (Flask-Babel) to support German and English transparently.

### Architecture Layers

```
┌─────────────────────────────────────────────────────────────┐
│                  Frontend (React + i18next)                  │
│  - Language detection: localStorage → browser → English      │
│  - Translation lookup: de.json / en.json files              │
│  - UI: Ant Design locale + custom t() calls               │
└─────────────────────────────────────────────────────────────┘
                              ↓↑
                    Accept-Language Header
                    (frontend sends on API calls)
                              ↓↑
┌─────────────────────────────────────────────────────────────┐
│               Backend (Flask + Flask-Babel)                  │
│  - Locale selection: Accept-Language header → German default │
│  - Error messages: Marked with _() for translation         │
│  - Response: Localized based on request locale             │
└─────────────────────────────────────────────────────────────┘
```

---

## Supported Languages

| Code | Name    | Frontend  | Backend   |
| ---- | ------- | --------- | --------- |
| `de` | Deutsch | Default   | Default   |
| `en` | English | Supported | Supported |

---

## Language Detection Flow

### Frontend

1. **localStorage** — User's saved preference (`i18nextLng`)
2. **Browser language** — `navigator.language`
3. **Fallback** — English (`en`)

### Backend

1. **Accept-Language header** — From client request
2. **Supported locale match** — Check against `['de', 'en']`
3. **Fallback** — German (`de`)

---

## Communication Pattern

### Frontend Sends

```
POST /api/customers -H "Accept-Language: en"
{
  "name": "John",
  "email": "john@example.com"
}
```

### Backend Processes

```python
@babel.localeselector
def get_locale() -> str:
    # Uses Accept-Language to select locale
    # Error messages translated in response locale
```

### Backend Responds

```json
{
  "error": "Email is required",
  "code": "VALIDATION_ERROR"
}
```

**Key Design:** Frontend does NOT re-translate backend messages; it uses them directly as strings.

---

## API Response Contract

- **`code`** — Always English (for programmatic use by frontend)
- **`message` / `error`** — Localized based on request's Accept-Language header
- **Fallback** — English if Accept-Language is unsupported

---

## Frontend Implementation

**Files to implement:** See [i18n-setup.md](../../../../guides/localization/frontend/i18n-setup.md)

**Key files:**

- `App/Frontend/src/shared/i18n/locales/` — Shared translations (de.json, en.json)
- `App/Frontend/src/components/*/i18n/` — Component-specific translations
- `App/Frontend/src/main.tsx` — Ant Design locale configuration

---

## Backend Implementation

**Files to implement:** See [i18n-marking-strings.md](../../../../guides/localization/backend/i18n-marking-strings.md)

**Key files:**

- `App/Backend/babel.cfg` — pybabel configuration
- `App/Backend/translations/` — Translation files (messages.po, messages.mo)
- `App/Backend/app/config/babel.py` — Flask-Babel initialization

---

## Key Design Decisions

| Decision                           | Rationale                                                |
| ---------------------------------- | -------------------------------------------------------- |
| **No UI re-translation of errors** | Backend knows context; frontend just displays            |
| **Accept-Language header**         | Standard HTTP mechanism for locale preference            |
| **localStorage for frontend**      | Persists user language preference across sessions        |
| **Gettext for backend**            | Standard Django/Flask i18n pattern                       |
| **i18next for frontend**           | Industry standard with excellent React support           |
| **Ant Design locale pairing**      | Native component support for formatting (dates, numbers) |

---

## Testing & Validation

- **Frontend:** Mock i18next; test language switching
- **Backend:** Mock Accept-Language header; verify .mo files
- See [i18n-testing.md](../../../../guides/testing/i18n-integration-testing.md)

---

## Deployment

- **Frontend:** JSON files bundled in dist/ by Vite
- **Backend:** .mo files compiled during Docker build
- See [i18n-ci-cd.md](../../../../guides/localization/i18n-ci-cd.md)

---

## References

- [i18next Docs](https://www.i18next.com/)
- [Flask-Babel Docs](https://python-babel.github.io/flask-babel/)
- [Ant Design Localization](https://ant.design/components/config-provider/#locale)
