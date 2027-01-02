import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, waitFor, within, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { YearProvider } from '@shared/context'
import { useIsMobile } from '@shared/hooks'
import CustomerList from './CustomerList'
import type { Customer } from '@shared/types'
import { StaticAuthProvider } from '@/tests/staticAuth'

vi.mock('@shared/hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@shared/hooks')>()
  return { ...actual, useIsMobile: vi.fn() }
})

const mockUseIsMobile = vi.mocked(useIsMobile)

/**
 * Test wrapper providing the i18n, Ant Design `App`, and year context
 * CustomerList (via EntityList and CustomerForm) needs for message hooks and
 * the current-year filter.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>
        <StaticAuthProvider>
          <YearProvider>{children}</YearProvider>
        </StaticAuthProvider>
      </App>
    </I18nextProvider>
  )
}

describe('CustomerList', () => {
  beforeEach(() => {
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
  })

  const customerWithPendingChange: Customer = {
    id: 1,
    first_name: 'Ada',
    last_name: 'Lovelace',
    email: 'ada@test.example.com',
    phone: null,
    street: 'Old Street 1',
    city: 'Berlin',
    postal_code: '10115',
    notes: null,
    winning_numbers: [],
    data_origin: 'customer',
    created_at: '2025-11-23T18:00:00Z',
    updated_at: '2025-11-23T18:00:00Z',
    pending_contact_change: {
      first_name: 'Ada',
      last_name: 'Lovelace',
      street: 'New Street 2',
      city: 'Hamburg',
      postal_code: '20095',
      requested_at: '2026-08-01T12:00:00Z',
    },
  }

  const customerWithoutPendingChange: Customer = {
    id: 2,
    first_name: 'Grace',
    last_name: 'Hopper',
    email: 'grace@test.example.com',
    phone: null,
    street: 'Compiler Ave 3',
    city: 'Munich',
    postal_code: '80331',
    notes: null,
    winning_numbers: [],
    data_origin: null,
    created_at: '2025-11-23T18:00:00Z',
    updated_at: '2025-11-23T18:00:00Z',
    pending_contact_change: null,
  }

  const setupDefaultHandlers = () => {
    server.use(
      http.get('*/api/customers', () =>
        HttpResponse.json({
          customers: [customerWithPendingChange, customerWithoutPendingChange],
          total: 2,
          page: 1,
          per_page: 50,
          total_pages: 1,
        })
      ),
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
      )
    )
  }

  it('shows accept/reject actions only for a customer with a pending contact change', async () => {
    setupDefaultHandlers()

    render(<CustomerList />, { wrapper: TestWrapper })

    await screen.findByText('Ada Lovelace')
    await screen.findByText('Grace Hopper')
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    })

    const adaRow = screen.getByText('Ada Lovelace').closest('tr')
    const graceRow = screen.getByText('Grace Hopper').closest('tr')
    expect(adaRow).not.toBeNull()
    expect(graceRow).not.toBeNull()

    // Ant Design's CheckOutlined/CloseOutlined icons render with these
    // aria-labels — matches the convention used by other additionalActions
    // tests in this codebase (e.g. OrganizationList's DeleteOutlined/UndoOutlined).
    expect(
      within(adaRow!).getByRole('button', { name: 'Kontaktänderung übernehmen' })
    ).toBeInTheDocument()
    expect(
      within(adaRow!).getByRole('button', { name: 'Kontaktänderung ablehnen' })
    ).toBeInTheDocument()
    expect(
      within(graceRow!).queryByRole('button', { name: 'Kontaktänderung übernehmen' })
    ).not.toBeInTheDocument()
    expect(
      within(graceRow!).queryByRole('button', { name: 'Kontaktänderung ablehnen' })
    ).not.toBeInTheDocument()
  })

  it.each([false, true])('shows who entered the customer data (mobile: %s)', async (isMobile) => {
    mockUseIsMobile.mockReturnValue({ isMobile, isTablet: false })
    setupDefaultHandlers()

    render(<CustomerList />, { wrapper: TestWrapper })
    await screen.findByText('Ada Lovelace')
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    })

    const container = isMobile ? '.ant-card' : 'tr'
    expect(screen.getByText('Daten vom Kunden (App)').closest(container)).toHaveTextContent(
      'Ada Lovelace'
    )
    expect(screen.getByText('Herkunft der Daten unbekannt').closest(container)).toHaveTextContent(
      'Grace Hopper'
    )
  })

  it('shows the proposed contact values in a tooltip on the accept action', async () => {
    setupDefaultHandlers()

    render(<CustomerList />, { wrapper: TestWrapper })

    await screen.findByText('Ada Lovelace')
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    })

    const adaRow = screen.getByText('Ada Lovelace').closest('tr')
    expect(adaRow).not.toBeNull()

    const acceptButton = within(adaRow!).getByRole('button', { name: 'Kontaktänderung übernehmen' })
    // Ant Design disables pointer-events on this button while its Tooltip
    // hover-detection would otherwise apply — bypass with fireEvent per
    // .agents/AGENTS.md §4's documented MSW/JSDOM pointer-events workaround.
    fireEvent.mouseOver(acceptButton)

    await waitFor(() => {
      expect(screen.getByText('New Street 2')).toBeInTheDocument()
      expect(screen.getByText('20095 Hamburg')).toBeInTheDocument()
    })
  })

  it('renders customers as cards on mobile and expands to show details', async () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    setupDefaultHandlers()

    render(<CustomerList />, { wrapper: TestWrapper })

    await waitFor(() => screen.getByText('Ada Lovelace'))
    // Card starts collapsed: compact content (name, email) visible, but
    // expanded-only content (the street address, via AddressRenderer) is
    // not yet in the DOM. (The compact card already shows the email
    // directly, so the street — only rendered in the expanded section — is
    // the reliable signal of collapsed vs. expanded state.)
    expect(screen.queryByText('Old Street 1')).not.toBeInTheDocument()

    // In mobile-card mode, EntityList swaps the desktop header's create
    // button for a floating action button (FAB) — see EntityList.tsx's
    // isMobileCardMode branch. Both the FAB and the desktop header button
    // share the same accessible name ("Neuer Kunde", from
    // entity_list.new_entity), so a name-only query can't tell them apart —
    // disambiguate via the FAB's `.ant-float-btn` wrapper class.
    const newCustomerButtons = screen.getAllByRole('button', { name: /neuer kunde/i })
    expect(newCustomerButtons).toHaveLength(1)
    expect(newCustomerButtons[0]).toHaveClass('ant-float-btn')

    // The desktop header's "Neuer Kunde" create button (EntityListHeader,
    // rendered without the ant-float-btn class) must be gone.
    expect(newCustomerButtons.some((btn) => !btn.classList.contains('ant-float-btn'))).toBe(false)

    fireEvent.click(screen.getByText('Ada Lovelace'))

    await waitFor(() => expect(screen.getByText('Old Street 1')).toBeInTheDocument())
  })

  it('offers the personal-data export action on every customer row', async () => {
    setupDefaultHandlers()

    render(<CustomerList />, { wrapper: TestWrapper })

    await screen.findByText('Ada Lovelace')
    await screen.findByText('Grace Hopper')
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    })

    for (const name of ['Ada Lovelace', 'Grace Hopper']) {
      const row = screen.getByText(name).closest('tr')!
      expect(
        within(row).getByRole('button', { name: 'Personenbezogene Daten exportieren (DSGVO)' })
      ).toBeInTheDocument()
    }
  })

  it('shows the translated lock message when a drawn year refuses a winning number removal', async () => {
    server.use(
      http.get('*/api/customers', () =>
        HttpResponse.json({
          customers: [
            {
              ...customerWithoutPendingChange,
              winning_numbers: [{ id: 7, number: 77, year: 2025 }],
            },
          ],
          total: 1,
          page: 1,
          per_page: 50,
          total_pages: 1,
        })
      ),
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
      ),
      http.delete('*/api/customers/winning-numbers/7', () =>
        HttpResponse.json(
          { error: 'raw backend text', error_code: 'winning_number.locked_after_draw' },
          { status: 400 }
        )
      )
    )

    render(<CustomerList />, { wrapper: TestWrapper })

    await screen.findByText('Grace Hopper')
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    })

    fireEvent.click(screen.getByText('77'))
    fireEvent.click(await screen.findByRole('button', { name: /ja/i }))

    expect(
      await screen.findByText(
        'Für dieses Jahr wurde bereits eine Ziehung durchgeführt. Gewinnzahlen können nicht mehr entfernt oder einem anderen Kunden zugeordnet werden.'
      )
    ).toBeInTheDocument()
    expect(screen.queryByText('raw backend text')).not.toBeInTheDocument()
  })

  it('shows the translated lock message when a drawn year refuses adding a winning number', async () => {
    server.use(
      http.get('*/api/customers', () =>
        HttpResponse.json({
          customers: [{ ...customerWithoutPendingChange, winning_numbers: [] }],
          total: 1,
          page: 1,
          per_page: 50,
          total_pages: 1,
        })
      ),
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
      ),
      http.post('*/api/customers/:customerId/winning-numbers', () =>
        HttpResponse.json(
          { error: 'raw backend text', error_code: 'winning_number.add_locked_after_draw' },
          { status: 400 }
        )
      )
    )

    render(<CustomerList />, { wrapper: TestWrapper })

    await screen.findByText('Grace Hopper')
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    })

    fireEvent.click(screen.getByText('Hinzufügen'))
    const input = await screen.findByPlaceholderText('Nummer...')
    fireEvent.change(input, { target: { value: '78' } })
    fireEvent.keyDown(input, { key: 'Enter', code: 'Enter', keyCode: 13 })

    expect(
      await screen.findByText(
        'Für dieses Jahr wurde bereits eine Ziehung durchgeführt. Es können keine Gewinnzahlen mehr hinzugefügt werden.'
      )
    ).toBeInTheDocument()
    expect(screen.queryByText('raw backend text')).not.toBeInTheDocument()
  })

  it.each([
    {
      errorCode: 'customer_account.release_pending',
      text: 'Die Löschung ist noch nicht abgeschlossen, weil das Portal-Konto des Kunden nicht freigegeben werden konnte. Bitte wiederholen Sie die Löschung später.',
      reloads: true,
    },
    {
      errorCode: 'customer_account.busy',
      text: 'Das Kundenkonto wird gerade verwendet. Bitte versuchen Sie es in Kürze erneut.',
      reloads: false,
    },
  ])('shows the translated text when a delete answers 409 $errorCode', async (testCase) => {
    setupDefaultHandlers()
    let deleted = false
    server.use(
      http.get('*/api/customers', () =>
        HttpResponse.json({
          // An interrupted anonymization has already scrubbed the row.
          customers: [
            deleted
              ? { ...customerWithoutPendingChange, first_name: '[anonymisiert]', last_name: '' }
              : customerWithoutPendingChange,
          ],
          total: 1,
          page: 1,
          per_page: 50,
          total_pages: 1,
        })
      ),
      http.get('*/api/customers/2/deletion-preview', () =>
        HttpResponse.json({ outcome: 'deleted', open_prizes: 0 })
      ),
      http.delete('*/api/customers/2', () => {
        deleted = true
        return HttpResponse.json(
          { error: 'raw backend text', error_code: testCase.errorCode },
          { status: 409 }
        )
      })
    )

    render(<CustomerList />, { wrapper: TestWrapper })

    const row = (await screen.findByText('Grace Hopper')).closest('tr')!
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    })
    fireEvent.click(within(row).getByRole('button', { name: i18n.t('help.entityList.delete') }))
    const confirm = await screen.findByRole('button', { name: i18n.t('entity_list.yes') })
    await waitFor(() => expect(confirm).toBeEnabled())
    fireEvent.click(confirm)

    expect(await screen.findByText(testCase.text)).toBeInTheDocument()
    expect(screen.queryByText('raw backend text')).not.toBeInTheDocument()
    if (testCase.reloads) {
      expect(await screen.findByText(/\[anonymisiert\]/)).toBeInTheDocument()
      await waitFor(() => {
        expect(document.querySelector('.ant-spin-spinning')).toBeNull()
      })
    } else {
      expect(screen.getByText('Grace Hopper')).toBeInTheDocument()
    }
  })

  it.each(['added', 'removed'])(
    'keeps the search after a winning number was %s',
    async (change) => {
      const searches: (string | null)[] = []
      let writes = 0
      server.use(
        http.get('*/api/customers', ({ request }) => {
          searches.push(new URL(request.url).searchParams.get('search'))
          return HttpResponse.json({
            customers: [
              {
                ...customerWithoutPendingChange,
                winning_numbers: [{ id: 7, number: 77, year: 2025 }],
              },
            ],
            total: 1,
            page: 1,
            per_page: 50,
            total_pages: 1,
          })
        }),
        http.get('*/api/year', () =>
          HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
        ),
        http.post('*/api/customers/:customerId/winning-numbers', () => {
          writes += 1
          return HttpResponse.json({ id: 8, number: 78, year: 2025 }, { status: 201 })
        }),
        http.get('*/api/customers/2', () => HttpResponse.json(customerWithoutPendingChange)),
        http.delete('*/api/customers/winning-numbers/7', () => {
          writes += 1
          return HttpResponse.json({ message: 'ok' })
        })
      )
      const idle = () =>
        waitFor(() => expect(document.querySelector('.ant-spin-spinning')).toBeNull())

      render(<CustomerList />, { wrapper: TestWrapper })
      await screen.findByText('Grace Hopper')
      await idle()
      const search = screen.getByRole('searchbox')
      fireEvent.change(search, { target: { value: 'Hopper' } })
      await waitFor(() => expect(searches.at(-1)).toBe('Hopper'))
      await idle()
      const loadsBefore = searches.length

      if (change === 'added') {
        fireEvent.click(screen.getByText('Hinzufügen'))
        const input = await screen.findByPlaceholderText('Nummer...')
        fireEvent.change(input, { target: { value: '78' } })
        fireEvent.keyDown(input, { key: 'Enter', code: 'Enter', keyCode: 13 })
      } else {
        fireEvent.click(screen.getByText('77'))
        fireEvent.click(await screen.findByRole('button', { name: /ja/i }))
      }

      await waitFor(() => expect(searches.length).toBeGreaterThan(loadsBefore))
      await idle()
      expect(screen.getByRole('searchbox')).toHaveValue('Hopper')
      expect(searches.slice(loadsBefore)).toEqual(['Hopper'])
      expect(writes).toBe(1)
    }
  )
  it.each([
    [{ outcome: 'deleted', open_prizes: 0 }, /mit allen Gewinnzahlen endgültig gelöscht/],
    [{ outcome: 'anonymized', open_prizes: 2 }, /Noch nicht verteilte Gewinne: 2\..*anonymisiert/],
    [null, /Folgen konnten nicht geprüft werden/],
  ])('names the customer and the consequence before deleting (%o)', async (preview, expected) => {
    server.use(
      http.get('*/api/customers', () =>
        HttpResponse.json({
          customers: [customerWithoutPendingChange],
          total: 1,
          page: 1,
          per_page: 10,
          total_pages: 1,
        })
      ),
      http.get('*/api/customers/2/deletion-preview', () =>
        preview ? HttpResponse.json(preview) : new HttpResponse(null, { status: 500 })
      )
    )
    render(<CustomerList />, { wrapper: TestWrapper })
    await screen.findByText('Grace Hopper', { exact: false })

    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }))

    expect(await screen.findByText('Kunde „Grace Hopper“ löschen?')).toBeInTheDocument()
    expect(await screen.findByText(expected)).toBeInTheDocument()
  })

})
