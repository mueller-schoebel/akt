# i18n-ally Quick Reference Card

## Essential Commands

**Access in VS Code:** Press `Ctrl/Cmd + Shift + P`, then type the command name.

| Command                              | Function                        | Shortcut |
| ------------------------------------ | ------------------------------- | -------- |
| `i18n Ally: Open Translations`       | Open multi-language editor view | —        |
| `i18n Ally: Report Missing`          | List all untranslated keys      | —        |
| `i18n Ally: Report Unused`           | List keys not used in code      | —        |
| `i18n Ally: Add Key`                 | Create new translation key      | —        |
| `i18n Ally: Rename Key`              | Rename key across all files     | —        |
| `i18n Ally: Delete Key`              | Remove key from all languages   | —        |
| `i18n Ally: Refresh`                 | Rescan translation files        | —        |
| `i18n Ally: Restart Language Server` | Restart i18n-ally server        | —        |

## Inline Editing

Hover over any translation key in code to:

- 👁️ **Preview** the translation
- ✏️ **Click to edit** inline
- 📋 **Copy** the key reference

Example in React:

```tsx
const { t } = useTranslation('shared')
// Hover over 'auth.login.title' to preview ↓
<h1>{t('auth.login.title')}</h1>
//   ↑ click to inline edit
```

## Status Bar Indicator

Bottom-right corner shows translation status:

- 🟢 **All complete** — All keys translated in all languages
- 🟡 **Incomplete** — Shows count of missing translations (e.g., "de: 3, en: 1")
- 🔴 **Errors** — Click to see errors

Click the indicator to open the Translations view.

## Keyboard Shortcuts (Auto)

While typing in code:

- Type `t('` → Auto-complete shows available keys
- Select key → i18n-ally shows all available translations
- Press `Tab` → Accepts auto-complete

## Explorer View

Open Explorer → Look for **i18n Ally** section:

- View all translation files
- See missing keys per language
- Click to jump to usage in code
- Right-click for rename/delete options

## Translation File Coverage

View coverage percentage per language:

- Hover namespace → See "X of Y keys translated"
- Click → Show missing keys only

## Common Workflows

### ✅ Add New Translatable String

1. In component: `t('auth.new_feature.description')`
2. i18n-ally shows: "Missing in: de, en"
3. Press `i18n Ally: Add Key` OR click yellow indicator
4. Enter English translation (auto-added to both files)
5. Click to edit German translation
6. Auto-saved to `de.json` and `en.json`

### 🔍 Find Where Key is Used

1. Open Translations view (`i18n Ally: Open Translations`)
2. Find key → Click → Shows all usage locations
3. Click location → Jump to code

### 🏷️ Rename a Translation Key

1. Right-click key in Translations view
2. Select **Rename Key**
3. Enter new name
4. Auto-updates all references in code + both JSON files

### 📊 Check Translation Status

1. Press `i18n Ally: Report Missing`
2. See list of untranslated keys grouped by language
3. Work through the list in the Translations view

## File Locations Reference

**Frontend Translations:**

```
App/Frontend/src/shared/i18n/locales/
  ├── de.json          (German)
  ├── en.json          (English)
  └── [colocated in components]
      └── {ComponentName}/i18n/
          ├── de.json
          └── en.json
```

**Backend Translations:**

```
App/Backend/translations/
  ├── de/LC_MESSAGES/messages.po
  ├── de/LC_MESSAGES/messages.mo
  ├── en/LC_MESSAGES/messages.po
  └── en/LC_MESSAGES/messages.mo
```

## Tips

🎯 **Use hierarchical keys:** `auth.login.title` instead of `auth_login_title`
🎯 **Keep namespaces** using `shared:` prefix: `t('shared:auth.login.title')`
🎯 **Review status regularly** before committing to catch missing translations
🎯 **Use `Report Missing`** before opening a PR to ensure completeness
🎯 **Inline edit** when making small wording changes — faster than JSON files

## Troubleshooting

| Issue                         | Solution                                                            |
| ----------------------------- | ------------------------------------------------------------------- |
| Keys not auto-completing      | `i18n Ally: Restart Language Server`                                |
| Missing indicator not showing | Reload VS Code: `Developer: Reload Window`                          |
| Can't find i18n-ally section  | Ensure `.i18nrc.json` exists in project root                        |
| JSON files not updating       | Check file permissions; reload VS Code                              |
| Backend .po files not shown   | i18n-ally focuses on frontend JSON; use manual editor for .po files |

## Documentation

- **Full Setup Guide:** [i18n-ally Setup Guide](./i18n-ally-setup.md)
- **Project Architecture:** [i18n Architecture](../../documentation/architecture/backend/localization/i18n-architecture.md)
- **Frontend Guide:** [Frontend i18n Setup](./frontend/i18n-setup.md)
- **Backend Guide:** [Backend i18n Marking Strings](./backend/i18n-marking-strings.md)
- **Testing:** [i18n Testing](../testing/i18n-integration-testing.md)
