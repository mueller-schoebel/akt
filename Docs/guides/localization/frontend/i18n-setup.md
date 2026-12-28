# Frontend i18n Setup

Use **i18next** with colocated translations: shared strings + component-level files.

---

## Quick Start

```tsx
import { useTranslation } from 'react-i18next'

export function MyComponent() {
  const { t } = useTranslation('shared')
  return <button>{t('common.save')}</button>
}
```

---

## Add Component Translations

1. **Create i18n files:**

   ```
   src/components/DrawWizard/i18n/
   ├── de.json
   └── en.json
   ```

2. **Define keys (de.json):**

   ```json
   {
     "title": "Ziehungsprozess",
     "step1": { "heading": "Schritt 1: Preise auswählen" }
   }
   ```

3. **Register in i18n config** (`src/shared/i18n/i18n.ts`):

   ```typescript
   import drawWizardDe from '../../components/DrawWizard/i18n/de.json'
   import drawWizardEn from '../../components/DrawWizard/i18n/en.json'

   const resources = {
     de: { shared: deShared, drawWizard: drawWizardDe },
     en: { shared: enShared, drawWizard: drawWizardEn },
   }
   ```

4. **Use in component:**

   ```tsx
   const { t } = useTranslation('drawWizard')
   return <h1>{t('title')}</h1>
   ```

---

## Translation Patterns

| Pattern       | Example                                               | Usage           |
| ------------- | ----------------------------------------------------- | --------------- |
| **Simple**    | `t('common.save')`                                    | Static text     |
| **Variables** | `t('welcome', { name: 'John' })`                      | Dynamic content |
| **Plurals**   | `t(count === 1 ? 'item.one' : 'item.many')`           | Count-based     |
| **Rich text** | `<Trans i18nKey="terms"><a href="#">link</a></Trans>` | HTML components |

---

## Shared vs Component-Level

| Scope         | Files                                      | Examples                                    |
| ------------- | ------------------------------------------ | ------------------------------------------- |
| **Shared**    | `src/shared/i18n/locales/{de,en}.json`     | button.save, common.loading, error.notFound |
| **Component** | `src/components/Feature/i18n/{de,en}.json` | feature.title, form.description             |

---

## Language Switching

```tsx
import i18n from '@shared/i18n/i18n'

i18n.changeLanguage('de') // German
i18n.changeLanguage('en') // English
```

Ant Design locale auto-updates. For custom behavior, listen to `i18n.on('languageChanged')`.

---

## Testing

```tsx
import { render, screen } from '@testing-library/react'
import { MyComponent } from './MyComponent'

it('renders with translated text', () => {
  render(<MyComponent />)
  expect(screen.getByRole('button', { name: /save/i })).toBeInTheDocument()
})
```

For mocking i18next: See [Testing Guide](../../testing/i18n-integration-testing.md)

---

## Common Issues

| Issue                                | Cause                                 | Fix                                         |
| ------------------------------------ | ------------------------------------- | ------------------------------------------- |
| Key not found error                  | Typo or namespace not loaded          | Check spelling, verify i18n.ts registration |
| Text in German but should be English | Hardcoded string not wrapped in `t()` | Replace with `t()` call                     |
| Ant Design not switching locale      | ConfigProvider not updated            | App auto-updates; verify listener works     |
| Component-level file not loading     | Path incorrect or not in i18n.ts      | Verify file exists, check import path       |

---

## Best Practices

- ✅ Keep keys short: `button.save` not `save_button_label`
- ✅ Group by domain: `customer.form.name`, `customer.list.title`
- ✅ Test both languages
- ✅ Use `t()` everywhere, no hardcoded strings
- ❌ Avoid deep nesting: `entity.action.button.primary.hover`
- ❌ Don't duplicate translations in multiple files

---

## Links

- [Key Naming Conventions](./i18n-key-naming.md)
- [Backend String Marking](../backend/i18n-marking-strings.md)
- [Testing](../../testing/i18n-integration-testing.md)
- [i18next Docs](https://www.i18next.com/)
- [react-i18next Guide](https://react.i18next.com/)
