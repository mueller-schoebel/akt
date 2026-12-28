/**
 * DeliveryPreference tests.
 */

import { describe, it, expect } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../../../tests/mswServer'
import i18n from '../../../../i18n/i18n'
import { DeliveryPreference } from './DeliveryPreference'

const URL = '*/api/public/customer-portal/account/delivery-preference/test-org'

function renderSection() {
  render(
    <I18nextProvider i18n={i18n}>
      <DeliveryPreference orgSlug="test-org" accessToken="my-token" />
    </I18nextProvider>
  )
}

describe('DeliveryPreference', () => {
  it('saves a newly chosen method and reports switched open prizes', async () => {
    server.use(
      http.get(URL, () =>
        HttpResponse.json({ preferred_delivery_method: 'Versand', available_methods: ['Versand', 'Abholung'] })
      ),
      http.put(URL, () =>
        HttpResponse.json({
          preferred_delivery_method: 'Abholung',
          available_methods: ['Versand', 'Abholung'],
          applied_count: 2,
        })
      )
    )
    renderSection()
    await waitFor(() => expect(screen.getByRole('combobox')).toHaveValue('Versand'))

    const saveButton = screen.getByRole('button', { name: 'Versandart speichern' })
    expect(saveButton).toBeDisabled()

    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'Abholung' } })
    fireEvent.click(saveButton)

    await waitFor(() => {
      expect(
        screen.getByText('Gespeichert – 2 offene Gewinne wurden auf die neue Versandart umgestellt.')
      ).toBeInTheDocument()
    })
  })

  it('shows a translated error, never the raw backend message', async () => {
    server.use(
      http.get(URL, () =>
        HttpResponse.json({ preferred_delivery_method: null, available_methods: ['Versand'] })
      ),
      http.put(URL, () =>
        HttpResponse.json(
          { error_code: 'customer.not_linked', message: 'raw backend message' },
          { status: 404 }
        )
      )
    )
    renderSection()
    await waitFor(() => expect(screen.getByRole('combobox')).toBeInTheDocument())

    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'Versand' } })
    fireEvent.click(screen.getByRole('button', { name: 'Versandart speichern' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Bitte registriere zuerst eine Gewinnnummer bei dieser Veranstaltung.'
      )
    })
    expect(screen.queryByText(/raw backend message/)).not.toBeInTheDocument()
  })

  it('explains when the org has no delivery methods configured yet', async () => {
    server.use(
      http.get(URL, () => HttpResponse.json({ preferred_delivery_method: null, available_methods: [] }))
    )
    renderSection()

    await waitFor(() => {
      expect(
        screen.getByText('Der Veranstalter hat noch keine Versandarten festgelegt.')
      ).toBeInTheDocument()
    })
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument()
  })
})
