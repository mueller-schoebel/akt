import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { ThemeProvider } from '@shared/context'
import { palettes } from '@shared/styles/tokens'
import { LegalFooter } from './LegalFooter'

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
 * Test wrapper mirroring the app root: theme provider outside the antd App context.
 * @param props - Wrapper props.
 * @param props.children - Rendered tree.
 * @returns Wrapped tree.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <App>{children}</App>
      </ThemeProvider>
    </I18nextProvider>
  )
}

describe('LegalFooter', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('opens the Impressum in a modal that follows the dark theme (#866)', async () => {
    localStorage.setItem('theme-mode', 'dark')
    render(
      <TestWrapper>
        <LegalFooter />
      </TestWrapper>
    )

    fireEvent.click(screen.getByText('Impressum'))

    const dialog = await screen.findByRole('dialog')
    // The antd modal root carries the active theme's css variables (antd 6 cssVar mode).
    const modalRoot = dialog.closest('.ant-modal-css-var') as HTMLElement
    expect(cssCustomProperty(modalRoot, '--ant-modal-content-bg')).toBe(
      palettes.dark.surfaceVariant.toLowerCase()
    )
  })
})
