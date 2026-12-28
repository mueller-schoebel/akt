# Backend Localization Architecture (Flask-Babel)

**Purpose:** Understand how backend localization works using Flask-Babel and gettext, including the locale selection flow and API response localization.

---

## Overview

Backend localization provides server-side translation of user-facing strings (errors, validation messages, responses) using standard gettext infrastructure. The system respects the `Accept-Language` HTTP header from requests.

---

## System Components

### 1. Flask-Babel Initialization

Located in `app/config/babel.py`:

```python
from flask_babel import Babel

babel = Babel()

@babel.localeselector
def get_locale() -> str:
    """Select locale based on Accept-Language header."""
    # Check request Accept-Language header
    locale = request.accept_languages.best_match(SUPPORTED_LOCALES)
    return locale if locale else DEFAULT_LOCALE  # 'de'
```

**Integration:** Called in `create_app()` during Flask initialization.

### 2. Translation Files

```
App/Backend/translations/
├── babel.cfg                      # pybabel configuration
├── de/LC_MESSAGES/
│   ├── messages.po               # German source (human-editable)
│   └── messages.mo               # German compiled (runtime)
└── en/LC_MESSAGES/
    ├── messages.po               # English source
    └── messages.mo               # English compiled
```

**Note:** `.mo` files are binary, compiled from `.po` by pybabel.

### 3. Workflow Steps

```
Code
  ↓
1. Mark strings with _("text")
  ↓
2. Extract with pybabel → messages.pot
  ↓
3. Create .po files for each language
  ↓
4. Translate .po files (edit manually)
  ↓
5. Compile .po → .mo binary files
  ↓
Flask-Babel reads .mo at runtime
```

---

## Locale Selection Flow

```
Client Request
  ↓
Flask-Babel @localeselector hook
  ↓
Check: Accept-Language header?
  ├─ Yes: Match against ['de', 'en']
  │   ├─ Match found → Use it
  │   └─ No match → Fallback
  └─ No header: Fallback
  ↓
Fallback: German ('de')
  ↓
Select .mo file & translate strings
  ↓
Return localized response
```

---

## API Response Localization

### Example Request/Response

**Request (English client):**

```
GET /api/customers/999
Accept-Language: en
```

**Response (localized to English):**

```json
{
  "error": "Customer not found",
  "code": "CUSTOMER_NOT_FOUND"
}
```

**Request (German client):**

```
GET /api/customers/999
Accept-Language: de
```

**Response (localized to German):**

```json
{
  "error": "Kunde nicht gefunden",
  "code": "CUSTOMER_NOT_FOUND"
}
```

### Contract Design

- **`error` / `message`** — Localized user-facing string (client's language)
- **`code`** — Machine-readable constant (always English)
- **`status`** — HTTP status code (numeric, language-independent)

---

## Key Design Decisions

| Decision                             | Rationale                                                |
| ------------------------------------ | -------------------------------------------------------- |
| **Gettext + .po/.mo files**          | Standard Django/Flask pattern; excellent tooling support |
| **Accept-Language header**           | HTTP standard for locale preference                      |
| **German fallback**                  | German is project's default language                     |
| **No runtime string re-translation** | Backend knows context; frontend just displays            |
| **Compiled .mo files**               | Binary format is fast & compact at runtime               |

---

## Supported Locales

- `de` — German (default)
- `en` — English

---

## Implementation Guides

For step-by-step instructions:

- **[i18n-marking-strings.md](../../../../guides/localization/backend/i18n-marking-strings.md)** — How to mark, extract, translate, and compile strings
- **[i18n-testing.md](../../../../guides/testing/i18n-integration-testing.md)** — How to test localized responses
- **[i18n-ci-cd.md](../../../../guides/localization/i18n-ci-cd.md)** — Build & deploy translations

---

## References

- [Flask-Babel Docs](https://python-babel.github.io/flask-babel/)
- [GNU Gettext Manual](https://www.gnu.org/software/gettext/manual/)
- [i18next Docs](https://www.i18next.com/) (frontend equivalent)
