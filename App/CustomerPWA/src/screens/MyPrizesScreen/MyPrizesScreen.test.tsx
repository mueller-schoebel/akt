/**
 * MyPrizesScreen tests.
 */

import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse, delay } from 'msw'
import { server } from '../../tests/mswServer'
import i18n from '../../i18n/i18n'
import { MyPrizesScreen } from './MyPrizesScreen'
import { setAuthSession } from '../../utils/authSession'

function renderAt(path: string) {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/kunde/:orgSlug/meine-preise" element={<MyPrizesScreen />} />
        </Routes>
      </MemoryRouter>
    </I18nextProvider>
  )
}

/**
 * Picks a delivery method once it is offered. The card renders before the
 * delivery methods are loaded, and a change made that early can get lost.
 * @param name - The delivery method to pick.
 */
async function chooseDeliveryMethod(name: string) {
  await screen.findByRole('option', { name })
  fireEvent.change(screen.getByRole('combobox'), { target: { value: name } })
}

describe('MyPrizesScreen', () => {
  const currentYear = new Date().getFullYear()

  beforeEach(() => {
    localStorage.clear()
    server.use(
      http.get(
        `*/api/public/customer-portal/delivery-methods/test-org/${currentYear}`,
        async () => (await delay(100), 
          HttpResponse.json([
            { id: 1, name: 'Versand', is_default: true },
            { id: 2, name: 'Abholung', is_default: true },
          ]))
      )
    )
  })

  it('prompts to log in when not authenticated', () => {
    renderAt('/kunde/test-org/meine-preise')

    expect(screen.getByText('Bitte melde dich an, um deine Preise zu sehen.')).toBeInTheDocument()
  })

  it('lists the account’s assignments with status and delivery method', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([
          {
            id: 1,
            status: 'offen',
            delivery_method: 'Versand',
            pending_change_request: null,
            item_name: 'Adventskranz',
            donor_name: null,
            winning_number: 7,
            year: currentYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Test Organization',
            organization_slug: 'test-org',
          },
        ])
      )
    )

    renderAt('/kunde/test-org/meine-preise')

    await waitFor(() => {
      expect(screen.getByText('Adventskranz')).toBeInTheDocument()
    })
    expect(screen.getByText('In Bearbeitung')).toBeInTheDocument()
  })

  it('shows the org each prize belongs to', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([
          {
            id: 1,
            status: 'offen',
            delivery_method: 'Versand',
            pending_change_request: null,
            item_name: 'Adventskranz',
            donor_name: 'Bäckerei Müller',
            winning_number: 7,
            year: currentYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Test Organization',
            organization_slug: 'test-org',
          },
        ])
      )
    )

    renderAt('/kunde/test-org/meine-preise')

    await waitFor(() => {
      expect(screen.getByText('Test Organization')).toBeInTheDocument()
    })
    expect(screen.getByText(/Bäckerei Müller/)).toBeInTheDocument()
  })

  it('shows a pending-review notice for an unresolved change request', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([
          {
            id: 1,
            status: 'verteilt',
            delivery_method: 'Versand',
            pending_change_request: {
              delivery_method: 'Abholung',
              street: null,
              city: null,
              postal_code: null,
              requested_at: `${currentYear}-08-24T12:00:00+00:00`,
            },
            item_name: 'Adventskranz',
            donor_name: null,
            winning_number: 7,
            year: currentYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Test Organization',
            organization_slug: 'test-org',
          },
        ])
      )
    )

    renderAt('/kunde/test-org/meine-preise')

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(
        'Änderungsanfrage offen – wartet auf Prüfung durch den Veranstalter.'
      )
    })
    expect(screen.getByRole('status')).toHaveTextContent('Versandart: Versand → Abholung')
  })

  it('withdraws a pending change request', async () => {
    setAuthSession('my-token')
    const base = {
      id: 1,
      status: 'problem',
      delivery_method: 'Versand',
      item_name: 'Adventskranz',
      donor_name: null,
      winning_number: 7,
      year: currentYear,
      address: { street: null, city: null, postal_code: null },
    }
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([
          {
            ...base,
            pending_change_request: {
              delivery_method: 'Abholung',
              street: null,
              city: null,
              postal_code: null,
              requested_at: `${currentYear}-08-24T12:00:00+00:00`,
            },
            organization_name: 'Test Organization',
            organization_slug: 'test-org',
          },
        ])
      ),
      http.delete(
        '*/api/public/customer-portal/account/assignments/test-org/1/change-request',
        () => HttpResponse.json({ ...base, pending_change_request: null })
      )
    )

    renderAt('/kunde/test-org/meine-preise')
    await waitFor(() => expect(screen.getByRole('status')).toBeInTheDocument())

    fireEvent.click(await screen.findByRole('button', { name: 'Anfrage zurückziehen' }))

    await waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument())
    expect(screen.getByText('Test Organization')).toBeInTheDocument()
    expect(screen.getByRole('combobox')).not.toBeDisabled()
  })

  it('applies a delivery-method change and reflects it after saving', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([
          {
            id: 1,
            status: 'offen',
            delivery_method: 'Versand',
            pending_change_request: null,
            item_name: 'Adventskranz',
            donor_name: null,
            winning_number: 7,
            year: currentYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Test Organization',
            organization_slug: 'test-org',
          },
        ])
      ),
      http.put('*/api/public/customer-portal/account/assignments/test-org/1', () =>
        HttpResponse.json({
          id: 1,
          status: 'offen',
          delivery_method: 'Abholung',
          pending_change_request: null,
          item_name: 'Adventskranz',
          donor_name: null,
          winning_number: 7,
          year: currentYear,
          address: { street: null, city: null, postal_code: null },
        })
      )
    )

    renderAt('/kunde/test-org/meine-preise')
    await chooseDeliveryMethod('Abholung')
    fireEvent.click(screen.getByRole('button', { name: 'Versandart speichern' }))

    await waitFor(() => {
      expect(screen.getByRole('combobox')).not.toBeDisabled()
      expect(screen.getByRole('combobox')).toHaveValue('Abholung')
    })
    expect(screen.queryByRole('button', { name: 'Versandart speichern' })).not.toBeInTheDocument()
  })

  it('shows a translated error, never the raw backend message, when saving fails', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([
          {
            id: 1,
            status: 'offen',
            delivery_method: 'Versand',
            pending_change_request: null,
            item_name: 'Adventskranz',
            donor_name: null,
            winning_number: 7,
            year: currentYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Test Organization',
            organization_slug: 'test-org',
          },
        ])
      ),
      http.put('*/api/public/customer-portal/account/assignments/test-org/1', () =>
        HttpResponse.json(
          {
            error_code: 'draw_assignment.delivery_method_invalid',
            message: 'raw backend message should never render',
          },
          { status: 400 }
        )
      )
    )

    renderAt('/kunde/test-org/meine-preise')
    await chooseDeliveryMethod('Abholung')
    fireEvent.click(screen.getByRole('button', { name: 'Versandart speichern' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Bitte wähle eine der verfügbaren Versandarten.'
      )
    })
    expect(screen.queryByText(/raw backend message/)).not.toBeInTheDocument()
    expect(screen.getByRole('combobox')).toHaveValue('Versand')
  })

  it('defaults to the current year, letting older years be selected via the year pills', async () => {
    setAuthSession('my-token')
    const lastYear = currentYear - 1
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([
          {
            id: 1,
            status: 'offen',
            delivery_method: `Versand ${lastYear}`,
            pending_change_request: null,
            item_name: `Preis ${lastYear}`,
            donor_name: null,
            winning_number: 5,
            year: lastYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Test Organization',
            organization_slug: 'test-org',
          },
          {
            id: 2,
            status: 'offen',
            delivery_method: `Versand ${currentYear}`,
            pending_change_request: null,
            item_name: `Preis ${currentYear}`,
            donor_name: null,
            winning_number: 6,
            year: currentYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Test Organization',
            organization_slug: 'test-org',
          },
        ])
      ),
      http.get(`*/api/public/customer-portal/delivery-methods/test-org/${lastYear}`, () =>
        HttpResponse.json([{ id: 10, name: `Versand ${lastYear}`, is_default: true }])
      ),
      http.get(`*/api/public/customer-portal/delivery-methods/test-org/${currentYear}`, () =>
        HttpResponse.json([{ id: 20, name: `Versand ${currentYear}`, is_default: true }])
      )
    )

    renderAt('/kunde/test-org/meine-preise')

    await waitFor(() => expect(screen.getByText(`Preis ${currentYear}`)).toBeInTheDocument())
    expect(screen.queryByText(`Preis ${lastYear}`)).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('radio', { name: String(lastYear) }))

    await waitFor(() => expect(screen.getByText(`Preis ${lastYear}`)).toBeInTheDocument())
    expect(screen.queryByText(`Preis ${currentYear}`)).not.toBeInTheDocument()
  })

  it('still offers a year pill to reach a past year when the account has no current-year assignments at all', async () => {
    setAuthSession('my-token')
    const lastYear = currentYear - 1
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([
          {
            id: 1,
            status: 'offen',
            delivery_method: `Versand ${lastYear}`,
            pending_change_request: null,
            item_name: `Preis ${lastYear}`,
            donor_name: null,
            winning_number: 5,
            year: lastYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Test Organization',
            organization_slug: 'test-org',
          },
        ])
      ),
      http.get(`*/api/public/customer-portal/delivery-methods/test-org/${lastYear}`, () =>
        HttpResponse.json([{ id: 10, name: `Versand ${lastYear}`, is_default: true }])
      )
    )

    renderAt('/kunde/test-org/meine-preise')

    await waitFor(() => {
      expect(
        screen.getByText(`Keine registrierten Gewinnnummern für ${currentYear}.`)
      ).toBeInTheDocument()
    })
    expect(screen.queryByText(`Preis ${lastYear}`)).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('radio', { name: String(lastYear) }))

    await waitFor(() => expect(screen.getByText(`Preis ${lastYear}`)).toBeInTheDocument())
  })

  it('aggregates assignments from multiple orgs in one list (HAP-45)', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([
          {
            id: 1,
            status: 'offen',
            delivery_method: 'Versand',
            pending_change_request: null,
            item_name: 'Preis A',
            donor_name: null,
            winning_number: 1,
            year: currentYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Org A',
            organization_slug: 'org-a',
          },
          {
            id: 2,
            status: 'offen',
            delivery_method: 'Versand',
            pending_change_request: null,
            item_name: 'Preis B',
            donor_name: null,
            winning_number: 2,
            year: currentYear,
            address: { street: null, city: null, postal_code: null },
            organization_name: 'Org B',
            organization_slug: 'org-b',
          },
        ])
      ),
      http.get(`*/api/public/customer-portal/delivery-methods/org-a/${currentYear}`, () =>
        HttpResponse.json([])
      ),
      http.get(`*/api/public/customer-portal/delivery-methods/org-b/${currentYear}`, () =>
        HttpResponse.json([])
      )
    )

    // The entry point org (test-org) doesn't even need to be one of the
    // orgs represented — the list reflects the account, not the route.
    renderAt('/kunde/test-org/meine-preise')

    await waitFor(() => expect(screen.getByText('Preis A')).toBeInTheDocument())
    expect(screen.getByText('Preis B')).toBeInTheDocument()
    expect(screen.getByText('Org A')).toBeInTheDocument()
    expect(screen.getByText('Org B')).toBeInTheDocument()
  })

  it('shows the empty-state message when there are no assignments', async () => {
    setAuthSession('my-token')
    server.use(
      http.get('*/api/public/customer-portal/account/assignments', () =>
        HttpResponse.json([])
      )
    )

    renderAt('/kunde/test-org/meine-preise')

    await waitFor(() => {
      expect(
        screen.getByText('Du hast noch keine registrierten Gewinnnummern.')
      ).toBeInTheDocument()
    })
  })

  it('shows the loading animation while prizes are in flight', () => {
    setAuthSession('my-token')
    server.use(
      http.get(
        '*/api/public/customer-portal/account/assignments',
        () => new Promise(() => {}) // never resolves
      )
    )

    renderAt('/kunde/test-org/meine-preise')

    expect(screen.getByRole('status')).toBeInTheDocument()
    expect(screen.getByText('Preise werden geladen …')).toBeInTheDocument()
    expect(screen.getByTestId('loading-tree-svg')).toBeInTheDocument()
  })
})
