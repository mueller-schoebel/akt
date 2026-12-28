---
name: i18n-ally-translation-management
description: Guides managing frontend translations (de.json/en.json) with the i18n-ally VS Code extension — adding keys, finding missing/unused translations, renaming keys. Use when adding user-facing strings or auditing i18n coverage.
---

# i18n-ally Translation Management Skill

## Purpose

Manage translations for the AdventskalenderTombola frontend using **i18n-ally** VS Code extension. This skill covers:

- Setting up and configuring i18n-ally
- Finding and adding missing translations
- Ensuring translation coverage before merging
- Inline editing and key management

## Prerequisites

- VS Code installed with i18n-ally extension (auto-recommended)
- Project has `.i18nrc.json` configuration (✅ already set up)
- Frontend translation files exist:
  - `App/Frontend/src/shared/i18n/locales/shared.de.json`
  - `App/Frontend/src/shared/i18n/locales/shared.en.json`

## Quick Start

### 1. Verify i18n-ally is Running

1. Open VS Code at project root
2. Open any React component using i18n
3. Look at bottom-right status bar
4. Should show 🟢 (all translated) or 🟡 with counts (missing)

### 2. Add a New Translatable String

In a React component:

```tsx
import { useTranslation } from 'react-i18next'

export function MyComponent() {
  const { t } = useTranslation('shared')

  return <h1>{t('my_feature.new_screen.title')}</h1>
}
```

i18n-ally will show a **yellow indicator** for the missing key.

**Option A: Use Command**

- Press `Ctrl/Cmd + Shift + P`
- Type: `i18n Ally: Add Key`
- Enter key name: `my_feature.new_screen.title`
- Fill English translation
- Hover to fill German translation

**Option B: Click Yellow Indicator**

- Hover over the key
- Click the yellow indicator
- Auto-creates empty entries in both language files

### 3. Find Missing Translations

Before committing:

1. Press `Ctrl/Cmd + Shift + P`
2. Type: `i18n Ally: Report Missing`
3. Review the list
4. Add missing translations until list is empty

### 4. Rename a Translation Key

To rename `auth.login.title` → `auth.sign_in.title`:

1. Open Translations view: `i18n Ally: Open Translations`
2. Find the key in the tree
3. Right-click → **Rename Key**
4. Enter new name
5. All references in code + both JSON files auto-update

### 5. Check Translation Coverage

1. Open Explorer → Look for **i18n Ally** section
2. Expand translation namespaces
3. Hover over any namespace → See "X of Y keys translated"
4. 🟢 Green = complete, 🟡 Yellow = has gaps

## Common Workflows

### Workflow: Implement Feature with Full i18n

**Scenario:** Adding a new "Payment Method" settings screen

1. **Create component structure**

   ```tsx
   // src/screens/PaymentMethodScreen/PaymentMethodScreen.tsx
   import { useTranslation } from 'react-i18next'

   export function PaymentMethodScreen() {
     const { t } = useTranslation('shared')

     return (
       <div>
         <h1>{t('payment_method.settings.title')}</h1>
         <p>{t('payment_method.settings.description')}</p>
       </div>
     )
   }
   ```

2. **i18n-ally shows:** "Missing in: de, en"

3. **Add translations:**
   - `i18n Ally: Report Missing` → Shows the two keys
   - Use Translations view to fill both languages
   - German: "Zahlungsmethoden-Einstellungen"
   - English: "Payment Method Settings"

4. **Verify coverage:**
   - Status bar should turn 🟢 green
   - `i18n Ally: Report Missing` should be empty

5. **Commit with confidence:**
   ```bash
   git add .
   git commit -m "feat(payment): add payment method settings screen with i18n"
   ```

### Workflow: Fix Typo in Translated String

**Scenario:** "Zahlemethode" → "Zahlungsmethode" (missing 'ung')

1. Hover over key: `t('payment_method.settings.title')`
2. Click the preview to inline-edit
3. Fix the text: "Zahlungsmethode"
4. Auto-saved to `de.json`

### Workflow: Remove Unused Translations

**Scenario:** Deleted a feature but translations still exist

1. Press `Ctrl/Cmd + Shift + P`
2. Type: `i18n Ally: Report Unused`
3. Review list of keys not referenced in code
4. Right-click unused key in Translations view
5. Select **Delete Key**
6. Confirms removal from both `de.json` and `en.json`

## Advanced Features

### Organize Translations by Component

Use colocated pattern:

```
src/components/DrawWizard/
  ├── DrawWizard.tsx
  ├── DrawWizard.styles.ts
  └── i18n/                    ← Colocated translations
      ├── de.json
      └── en.json
```

Configure i18n.ts to load:

```tsx
const componentTranslations = await import(`../components/${componentName}/i18n/${lang}.json`)
```

i18n-ally will scan colocated files if configured in `.i18nrc.json`:

```json
{
  "resourceRoots": ["App/Frontend/src/shared/i18n/locales", "App/Frontend/src/components/**/i18n"]
}
```

### Inline Edit Translations

While writing code:

1. Type `t('auth.login.title')`
2. Hover over the key
3. See English translation inline: "Sign In"
4. Click to inline-edit
5. Change to German to compare: "Anmelden"
6. Auto-saves both files

### Use Namespaces

With namespace `shared`:

```tsx
const { t } = useTranslation('shared')
t('auth.login.title') // 'shared:auth.login.title' internally
```

## Troubleshooting

### i18n-ally Not Showing Status Bar Indicator

**Step 1:** Check `.i18nrc.json` exists

```bash
ls -la .i18nrc.json  # Should exist at project root
```

**Step 2:** Reload VS Code window

- `Ctrl/Cmd + Shift + P` → `Developer: Reload Window`

**Step 3:** Restart Language Server

- `Ctrl/Cmd + Shift + P` → `i18n Ally: Restart Language Server`

### Translation Keys Not Auto-Completing

**Step 1:** Restart Language Server

- `Ctrl/Cmd + Shift + P` → `i18n Ally: Restart Language Server`

**Step 2:** Verify JSON syntax in translation files

- Save file and run: `npm run lint:fix` (Frontend)

**Step 3:** Check `localesPaths` in `.vscode/settings.json`

```json
{
  "i18n-ally.localesPaths": ["App/Frontend/src/shared/i18n/locales"]
}
```

### Can't Find i18n Ally Section in Explorer

1. Reload VS Code: `Developer: Reload Window`
2. Check extension is installed: `code --install-extension lokalise.i18n-ally`
3. Verify `.i18nrc.json` is valid JSON (no syntax errors)

## Integration with Git Workflow

### Pre-Commit Checklist

Before `git push`:

1. ✅ Run `i18n Ally: Report Missing` → Should be empty
2. ✅ Verify status bar is 🟢 green
3. ✅ Test language switching in app
4. ✅ No console errors in dev tools

### PR Template Addition

Add to PR description:

```markdown
## Translations

- [ ] All user-facing strings marked with `t()`
- [ ] i18n Ally Report Missing is empty
- [ ] Both de.json and en.json have all keys
- [ ] Tested language switching in UI
```

## Validation in CI

The CI pipeline checks:

1. All extracted strings have translations
2. JSON syntax is valid
3. Coverage meets minimum threshold

See [i18n CI/CD Integration](../../../Docs/guides/localization/i18n-ci-cd.md) for validation scripts.

## Best Practices

✅ **DO:**

- Use hierarchical key naming: `feature.screen.element`
- Keep keys synchronized across languages
- Review translations for typos/clarity
- Test UI with both languages before merging
- Use i18n-ally for all key management

❌ **DON'T:**

- Manually edit .json files (use i18n-ally)
- Add keys without translations
- Leave untranslated keys in code
- Mix English and German in keys
- Forget to commit translation files

## Resources

- [i18n-ally GitHub](https://github.com/lokalise/i18n-ally)
- [Project i18n Architecture](../../../Docs/documentation/architecture/backend/localization/i18n-architecture.md)
- [i18n-ally Setup Guide](../../../Docs/guides/localization/i18n-ally-setup.md)
- [i18n-ally Quick Reference](../../../Docs/guides/localization/i18n-ally-quick-reference.md)
- [Frontend i18n Setup](../../../Docs/guides/localization/frontend/i18n-setup.md)
- [Contributing Guide](../../../Docs/guides/contributing-guide.md)

## Related Guides

- [Backend String Marking](../../../Docs/guides/localization/backend/i18n-marking-strings.md) — Gettext workflow (.po files)
- [Full-Stack i18n Integration](../../../Docs/guides/testing/i18n-integration-testing.md) — Verify translations work end-to-end
- [ESLint Rules for i18n](../../../Docs/guides/localization/frontend/eslint-i18n-rules.md) — Includes i18n linting
