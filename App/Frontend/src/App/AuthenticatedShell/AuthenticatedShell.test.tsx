import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App as AntApp } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { seedRefreshSession } from '@/tests/sessionHelpers'
import i18n from '@shared/i18n/i18n'
import { AuthProvider, AppProvider, ThemeProvider } from '@shared/context'
import { palettes } from '@shared/styles/tokens'
import { AuthenticatedShell } from './AuthenticatedShell'

/**
 * Reads a CSS custom property that the stylesheets set for an element. jsdom does not
 * resolve `var()`, so this walks the matching rules; antd 6 puts the active theme's
 * `--ant-*` values on the modal root.
 * @param element - Element whose matching rules are read.
 * @param name - Custom property name, e.g. `--ant-modal-content-bg`.
 * @returns The lower-cased declared value, or an empty string.
 */
function cssCustomProperty(element: Element, name: string): string {
  let value = ''
  for (const sheet of Array.from(document.styleSheets)) {
    for (const rule of Array.from(sheet.cssRules)) {
      if ('selectorText' in rule && element.matches((rule as CSSStyleRule).selectorText)) {
        value = (rule as CSSStyleRule).style.getPropertyValue(name) || value
      }
    }
  }
  return value.trim().toLowerCase()
}

/**
 * Test wrapper mirroring the app root (App.tsx): theme provider outside the antd App context.
 * @param props - Wrapper props.
 * @param props.children - Rendered tree.
 * @returns Wrapped tree.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <AntApp>
          <AuthProvider>
            <AppProvider>{children}</AppProvider>
          </AuthProvider>
        </AntApp>
      </ThemeProvider>
    </I18nextProvider>
  )
}

const orgUser = {
  id: 1,
  username: 'orguser',
  email: 'org@example.com',
  role: 'user',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'org-uuid-1',
}

describe('AuthenticatedShell sign-out confirmation', () => {
  /**
   * Stubs window.matchMedia so every media query does (desktop) or does not (mobile) match.
   * @param matches - Whether all media queries should match.
   */
  const stubMatchMedia = (matches: boolean) => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query) => ({
        matches,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    })
  }

  beforeEach(() => {
    localStorage.clear()
    stubMatchMedia(true)
    server.use(
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2026, updated_at: '2026-01-01T00:00:00Z' })
      ),
      http.get('*/api/auth/profile', () => HttpResponse.json({ user: orgUser }))
    )
  })

  it('renders the sign-out dialog with the dark theme when dark mode is active (#866)', async () => {
    localStorage.setItem('theme-mode', 'dark')
    seedRefreshSession()

    render(
      <TestWrapper>
        <AuthenticatedShell />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: 'Menü' }))
    fireEvent.click(await screen.findByText('Abmelden'))

    const dialog = await screen.findByRole('dialog')
    expect(dialog).toHaveTextContent('Sind Sie sicher, dass Sie sich abmelden möchten?')
    // The antd modal root carries the active theme's css variables (antd 6 cssVar mode).
    const modalRoot = dialog.closest('.ant-modal-css-var') as HTMLElement
    expect(cssCustomProperty(modalRoot, '--ant-modal-content-bg')).toBe(
      palettes.dark.surfaceVariant.toLowerCase()
    )
  })
})
