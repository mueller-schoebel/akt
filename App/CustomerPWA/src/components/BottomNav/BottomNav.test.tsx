/**
 * BottomNav tests.
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../i18n/i18n'
import { BottomNav } from './BottomNav'

function renderAt(path: string) {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={[path]}>
        <BottomNav />
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('BottomNav', () => {
  it('renders nothing outside an org-scoped route', () => {
    const { container } = renderAt('/')
    expect(container).toBeEmptyDOMElement()
  })

  it('renders all three tabs and marks the current one as active', () => {
    renderAt('/kunde/test-org/meine-preise')

    expect(screen.getByRole('link', { name: /Kalender/i })).not.toHaveAttribute('aria-current')
    expect(screen.getByRole('link', { name: /Meine Preise/i })).toHaveAttribute(
      'aria-current',
      'page'
    )
    expect(screen.getByRole('link', { name: /Konto/i })).not.toHaveAttribute('aria-current')
  })
})
