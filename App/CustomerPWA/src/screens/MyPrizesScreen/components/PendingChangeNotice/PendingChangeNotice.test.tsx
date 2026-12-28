/**
 * PendingChangeNotice tests.
 */

import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import i18n from '../../../../i18n/i18n'
import { PendingChangeNotice } from './PendingChangeNotice'

const request = {
  deliveryMethod: null,
  street: 'Hauptstr. 1',
  city: 'Berlin',
  postalCode: '10115',
  requestedAt: '2026-08-24T12:00:00+00:00',
}

describe('PendingChangeNotice', () => {
  it('renders an address-only request without a delivery-method line', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <PendingChangeNotice
          currentDeliveryMethod="Versand"
          request={request}
          busy={false}
          onWithdraw={vi.fn()}
        />
      </I18nextProvider>
    )

    expect(screen.getByRole('status')).toHaveTextContent('Neue Adresse: Hauptstr. 1, 10115 Berlin')
    expect(screen.queryByText(/Versandart:/)).not.toBeInTheDocument()
    expect(screen.getByText(/Gestellt am/)).toBeInTheDocument()
  })

  it('disables the withdraw button while busy', () => {
    const onWithdraw = vi.fn()
    render(
      <I18nextProvider i18n={i18n}>
        <PendingChangeNotice
          currentDeliveryMethod="Versand"
          request={request}
          busy
          onWithdraw={onWithdraw}
        />
      </I18nextProvider>
    )

    const button = screen.getByRole('button', { name: 'Anfrage zurückziehen' })
    expect(button).toBeDisabled()
    fireEvent.click(button)
    expect(onWithdraw).not.toHaveBeenCalled()
  })
})
