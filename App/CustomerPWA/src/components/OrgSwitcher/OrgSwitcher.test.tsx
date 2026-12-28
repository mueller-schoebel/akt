/**
 * OrgSwitcher tests.
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../i18n/i18n'
import { OrgSwitcher } from './OrgSwitcher'

const organizations = [
  { name: 'Sportverein Falken 04', slug: 'falken04', claimCount: 3 },
  { name: 'Weihnachtsmarkt Altstadt', slug: 'altstadt-markt', claimCount: 1 },
]

function renderSwitcher(onSelect = vi.fn(), onClose = vi.fn()) {
  render(
    <I18nextProvider i18n={i18n}>
      <OrgSwitcher
        organizations={organizations}
        activeSlug="falken04"
        onSelect={onSelect}
        onClose={onClose}
      />
    </I18nextProvider>
  )
  return { onSelect, onClose }
}

describe('OrgSwitcher', () => {
  it('lists every linked org with its claim count', () => {
    renderSwitcher()

    expect(screen.getByText('Sportverein Falken 04')).toBeInTheDocument()
    expect(screen.getByText('Weihnachtsmarkt Altstadt')).toBeInTheDocument()
    expect(screen.getByText('1 Los eingelöst')).toBeInTheDocument()
  })

  it('calls onSelect with the tapped org slug', () => {
    const { onSelect } = renderSwitcher()

    fireEvent.click(screen.getByText('Weihnachtsmarkt Altstadt'))

    expect(onSelect).toHaveBeenCalledWith('altstadt-markt')
  })

  it('calls onClose when the backdrop is clicked', () => {
    const { onClose } = renderSwitcher()

    fireEvent.click(screen.getByTestId('org-switcher-backdrop'))

    expect(onClose).toHaveBeenCalled()
  })

  it('calls onClose on Escape', () => {
    const { onClose } = renderSwitcher()

    fireEvent.keyDown(document, { key: 'Escape' })

    expect(onClose).toHaveBeenCalled()
  })
})
