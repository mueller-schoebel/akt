# Frontend i18n Testing Guide

## AI TL;DR

This guide provides testing patterns for verifying internationalization (i18n) in React components using `react-i18next` and Vitest.

- Key configurations in: [setup.ts](../../../App/Frontend/src/tests/setup.ts)
- Main hook: `useTranslation` from `react-i18next`

---

## Mocking i18next for Vitest

To ensure tests are fast and deterministic, mock `react-i18next` in [setup.ts](../../../App/Frontend/src/tests/setup.ts) so it returns the translation keys themselves. This avoids test failures when translations change:

```typescript
// In: /App/Frontend/src/tests/setup.ts
import i18n from '@shared/i18n/i18n'

vi.mock('react-i18next', () => ({
  I18nextProvider: ({ children }: { children: React.ReactNode }) => children,
  useTranslation: (ns?: string) => ({
    t: (key: string, options?: Record<string, unknown>) => i18n.t(key, ns ? { ns } : {}),
    i18n,
    ready: true,
  }),
  initReactI18next: {
    type: '3rdParty',
    init: vi.fn(),
  },
}))
```

---

## Test Patterns

### 1. Component Translation

Verify that labels render correctly by asserting on key patterns:

```typescript
import { render, screen } from '@testing-library/react'
import { LoginForm } from './LoginForm'

describe('LoginForm Translation', () => {
  it('renders labels using i18n keys', () => {
    render(<LoginForm />)
    expect(screen.getByLabelText('auth.login.username_or_email')).toBeInTheDocument()
  })
})
```

### 2. Language Switching & persistence

Verify that changing language updates the configuration and state:

```typescript
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import i18n from '@shared/i18n/i18n'
import { LanguageSelector } from './LanguageSelector'

describe('Language Switching', () => {
  it('switches language on select', async () => {
    const user = userEvent.setup()
    render(<LanguageSelector />)

    expect(i18n.language).toBe('en') // Default

    const select = screen.getByRole('combobox')
    await user.selectOption(select, 'de')

    expect(i18n.language).toBe('de')
    expect(localStorage.getItem('i18nextLng')).toBe('de')
  })
})
```

### 3. useLanguage Hook

Verify our custom wrapper hook [useLanguage.ts](../../../App/Frontend/src/shared/hooks/useLanguage/useLanguage.ts):

```typescript
import { renderHook, act } from '@testing-library/react'
import { useLanguage } from '@shared/hooks'

describe('useLanguage Hook', () => {
  it('returns current language and switcher function', () => {
    const { result } = renderHook(() => useLanguage())
    expect(typeof result.current.changeLanguage).toBe('function')

    act(() => {
      result.current.changeLanguage('de')
    })
    expect(result.current.language).toBe('de')
  })
})
```
