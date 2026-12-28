/**
 * LoadingAnimation Component Tests
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../i18n/i18n'
import { LoadingAnimation } from './LoadingAnimation'

function renderWithI18n(props: React.ComponentProps<typeof LoadingAnimation> = {}) {
  return render(
    <I18nextProvider i18n={i18n}>
      <LoadingAnimation {...props} />
    </I18nextProvider>
  )
}

describe('LoadingAnimation', () => {
  it('renders with role="status" and default accessible label', () => {
    renderWithI18n()

    const statusEl = screen.getByRole('status')
    expect(statusEl).toBeInTheDocument()
    expect(statusEl).toHaveAttribute('aria-label', 'Wird geladen …')
    expect(screen.getByText('Wird geladen …')).toBeInTheDocument()
  })

  it('renders custom label when provided', () => {
    renderWithI18n({ label: 'Preise werden geladen …' })

    const statusEl = screen.getByRole('status')
    expect(statusEl).toHaveAttribute('aria-label', 'Preise werden geladen …')
    expect(screen.getByText('Preise werden geladen …')).toBeInTheDocument()
  })

  it('renders all layers of the Christmas tree SVG', () => {
    const { container } = renderWithI18n()

    expect(screen.getByTestId('loading-tree-svg')).toBeInTheDocument()
    expect(container.querySelector('.pwa-tree-trunk')).toBeInTheDocument()
    expect(container.querySelector('.pwa-tree-tier-1')).toBeInTheDocument()
    expect(container.querySelector('.pwa-tree-tier-2')).toBeInTheDocument()
    expect(container.querySelector('.pwa-tree-tier-3')).toBeInTheDocument()
    expect(container.querySelector('.pwa-tree-star')).toBeInTheDocument()
    expect(container.querySelector('.pwa-tree-baubles')).toBeInTheDocument()
  })

  it('applies onPrimary variant styling', () => {
    const { container } = renderWithI18n({ variant: 'onPrimary', label: 'Kalender lädt' })

    const star = container.querySelector('.pwa-tree-star')
    expect(star).toHaveAttribute('fill', '#E8B95C')
    expect(screen.getByText('Kalender lädt')).toBeInTheDocument()
  })

  it('applies large size dimensions', () => {
    renderWithI18n({ size: 'large' })

    const svg = screen.getByTestId('loading-tree-svg')
    expect(svg).toHaveStyle({ width: '80px', height: '100px' })
  })
})
