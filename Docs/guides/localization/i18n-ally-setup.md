# i18n-ally Setup & Quick Start

**Purpose:** Get started with i18n-ally for managing translations directly in VS Code.

---

## Installation

The extension is auto-recommended on workspace open. To install manually:

```bash
code --install-extension lokalise.i18n-ally
```

Or: VS Code Extensions → Search "i18n Ally" (by Lokalize) → Install

---

## What It Does

✅ **Auto-complete translation keys** — Type `t('` → see suggestions  
✅ **Inline preview & edit** — Hover over key → see translation → click to edit  
✅ **Coverage dashboard** — See translation status per language (🟢🟡🔴)  
✅ **Find missing** — Command: `i18n Ally: Report Missing`  
✅ **Rename keys** — Rename across all languages at once

---

## Configuration

Project is pre-configured:

- `.i18nrc.json` — Scans translation files
- `.vscode/settings.json` — VS Code i18n-ally settings

### Supported Languages

- 🇩🇪 German (`de`)
- 🇬🇧 English (`en`)

### Translation File Locations

**Frontend (JSON):**

- `App/Frontend/src/shared/i18n/locales/de.json`
- `App/Frontend/src/shared/i18n/locales/en.json`
- `App/Frontend/src/components/*/i18n/{de,en}.json` (component-level)

**Backend (Gettext):**

- `App/Backend/translations/de/LC_MESSAGES/messages.po`
- `App/Backend/translations/en/LC_MESSAGES/messages.po`

---

## Common Workflows

### Add a New Translation

1. Type in component: `t('auth.new_key')`
2. Hover → see yellow indicator "Missing in: de, en"
3. Click indicator OR run: `i18n Ally: Add Key`
4. i18n-ally creates empty entries in both `de.json` and `en.json`
5. Fill both translations
6. Status bar turns 🟢 green when complete

### Find Where Key is Used

1. Open: **i18n Ally: Open Translations** view
2. Click key → shows all file references
3. Click file path to jump to usage

### Rename Translation Key

1. Run: **i18n Ally: Rename Key** (or right-click in view)
2. Type new name → i18n-ally updates all references in code + both language files

### Check Before Committing

```bash
# Press: i18n Ally: Report Missing
# Should show: "No missing keys"

# Check status bar: Should show 🟢 all complete
```

---

## Status Bar Indicators

| Icon | Meaning        | Action                                     |
| ---- | -------------- | ------------------------------------------ |
| 🟢   | All translated | Ready to commit                            |
| 🟡   | Some missing   | Click to see which (e.g., "de: 3 missing") |
| 🔴   | Critical gaps  | Review immediately                         |

---

## Essential Commands

Press `Ctrl/Cmd + Shift + P`:

| Command                              | Purpose                     |
| ------------------------------------ | --------------------------- |
| `i18n Ally: Open Translations`       | Multi-language editor view  |
| `i18n Ally: Report Missing`          | List untranslated keys      |
| `i18n Ally: Report Unused`           | List unused keys            |
| `i18n Ally: Add Key`                 | Create new translation      |
| `i18n Ally: Rename Key`              | Rename across all languages |
| `i18n Ally: Restart Language Server` | Fix sync issues             |

---

## Quick Troubleshooting

| Problem                      | Solution                             |
| ---------------------------- | ------------------------------------ |
| No autocomplete suggestions  | `i18n Ally: Restart Language Server` |
| Can't find translation files | Check `.i18nrc.json` exists in root  |
| Status bar missing           | `Developer: Reload Window`           |
| Translations not updating    | Clear localStorage + reload          |

For detailed troubleshooting: [i18n-troubleshooting.md](../../documentation/common-pitfalls/localization/i18n-troubleshooting.md)

---

## Key Settings

### `.i18nrc.json` (Root)

```json
{
  "locales": ["de", "en"],
  "defaultNamespace": "shared",
  "resourceRoots": ["App/Frontend/src/shared/i18n/locales"]
}
```

### `.vscode/settings.json` (i18n-ally section)

```json
{
  "i18n-ally.localesPaths": ["App/Frontend/src/shared/i18n/locales"],
  "i18n-ally.sourceLanguage": "en"
}
```

---

## Next Steps

1. **Open a component** with `useTranslation('shared')`
2. **Type** `t('auth.` → see autocomplete
3. **Hover** over key → preview translation
4. **Run** `i18n Ally: Report Missing` before every commit
5. **Review** [Frontend i18n Setup](./frontend/i18n-setup.md) for full implementation

---

## Resources

- [Official i18n-ally Docs](https://github.com/lokalise/i18n-ally)
- [System Architecture](../../documentation/architecture/backend/localization/i18n-architecture.md)
- [Frontend i18next Implementation](./frontend/i18n-setup.md)
- [Backend Gettext Implementation](./backend/i18n-marking-strings.md)
- [Testing i18n](../testing/i18n-integration-testing.md)
