# i18n-ally Setup Verification Checklist

## System Configuration Status

| Component                  | Status       | Details                                      | Location                                |
| -------------------------- | ------------ | -------------------------------------------- | --------------------------------------- |
| **VS Code Extension**      | ✅ Installed | `lokalise.i18n-ally` (v3.x+)                 | `.vscode/extensions.json`               |
| **Monorepo Recognition**   | ✅ Fixed     | Root `package.json` + workspace declarations | `package.json` + workspace config       |
| **Frontend Locales Setup** | ✅ Ready     | Shared + colocated component translations    | `App/Frontend/src/shared/i18n/locales/` |
| **Backend Locales Setup**  | ✅ Ready     | Gettext `.po` file structure                 | `App/Backend/translations/`             |
| **Supported Languages**    | ✅ Active    | German (`de`), English (`en`)                | `.i18nrc.json`                          |

---

## Configuration Files Reference

### Root Configuration (`.i18nrc.json`)

Scans and recognizes translation files:

- Frontend: `App/Frontend/src/shared/i18n/locales/{locale}.json`
- Frontend colocated: `App/Frontend/src/components/*/i18n/{locale}.json`
- Namespaces enabled with `shared` as default

### VS Code Settings (`.vscode/settings.json`)

- i18n-ally paths configured for monorepo structure
- Source language: English (`en`)
- Coverage reporting enabled
- HTML translation support enabled
- JSON formatting configured

### Extension Recommendations (`.vscode/extensions.json`)

- i18n-ally auto-recommended to new developers
- Other tooling (Prettier, ESLint) included

---

## Translation File Locations

### Frontend (React + i18next)

**Shared Translations:**

```
App/Frontend/src/shared/i18n/locales/
├── de.json
└── en.json
```

**Component-Level (Colocated):**

```
App/Frontend/src/components/FeatureName/i18n/
├── de.json
└── en.json
```

### Backend (Flask-Babel + Gettext)

**Locale Messages:**

```
App/Backend/translations/
├── de/LC_MESSAGES/
│   ├── messages.po
│   └── messages.mo
└── en/LC_MESSAGES/
    ├── messages.po
    └── messages.mo
```

---

## Locale & Language Detection

### Frontend Flow

1. **localStorage** `i18nextLng` (user preference)
2. **Browser language** (navigator.language)
3. **Fallback:** English (`en`)

### Backend Flow

1. **Accept-Language HTTP header** from client
2. **Supported locale match:** de, en
3. **Fallback:** German (`de`)

---

## Verification Steps

To verify i18n-ally is working correctly:

1. **Open React component** using `useTranslation('shared')`
2. **Type in editor:** `t('auth.` → should show autocomplete suggestions
3. **Hover over key:** `t('auth.login.title')` → should show live translation preview
4. **Check status bar:** Bottom-right should show translation status (🟢 = all complete, 🟡 = missing)
5. **Open Explorer:** Should see **i18n Ally** section with file tree

---

## Related Documentation

- **Setup guide:** [i18n-ally-setup.md](../../../guides/localization/i18n-ally-setup.md) — Installation & features
- **Quick reference:** [i18n-ally-quick-reference.md](../../../guides/localization/i18n-ally-quick-reference.md) — Commands & workflows
- **Architecture:** [i18n-architecture.md](../../architecture/backend/localization/i18n-architecture.md) — Full-stack design
- **Troubleshooting:** [i18n-troubleshooting.md](../../common-pitfalls/localization/i18n-troubleshooting.md) — Common issues & fixes
