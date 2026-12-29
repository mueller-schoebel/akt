import { describe, it, expect, beforeAll, beforeEach, afterEach, vi } from 'vitest'
import { render, screen, waitFor, within, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { server } from '@/tests/mswServer'
import { YearProvider } from '@shared/context'
import { AuthContext } from '@shared/context/AuthContext'
import type { AuthContextType, User, WinningNumberListItem } from '@shared/types'
import { useIsMobile } from '@shared/hooks'
import TicketList from './TicketList'

vi.mock('@shared/hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@shared/hooks')>()
  return { ...actual, useIsMobile: vi.fn() }
})

const mockUseIsMobile = vi.mocked(useIsMobile)

const baseUser: User = {
  id: 1,
  username: 'staff',
  email: 'staff@example.com',
  role: 'user',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'org-1',
  permissions: ['customers:read', 'customers:write', 'reports:read'],
}

/**
 * Builds a minimal auth context value for `user`.
 * @param user - The logged-in user.
 * @returns The context value.
 */
function authValue(user: User): AuthContextType {
  return {
    user,
    isAuthenticated: true,
    isSuperAdmin: false,
    isLoading: false,
    demoExpiresAt: null,
    login: async () => {},
    register: async () => {},
    logout: async () => {},
    refreshToken: async () => {},
    startDemo: async () => {},
    refreshProfile: async () => {},
  }
}

/**
 * Creates a test wrapper with i18n, antd App, auth, and year context.
 * @param user - The logged-in user whose permissions gate the toolbar.
 * @returns The wrapper component.
 */
function wrapperFor(user: User) {
  return function TestWrapper({ children }: { children: ReactNode }) {
    return (
      <I18nextProvider i18n={i18n}>
        <App>
          <AuthContext.Provider value={authValue(user)}>
            <YearProvider>{children}</YearProvider>
          </AuthContext.Provider>
        </App>
      </I18nextProvider>
    )
  }
}

const blankTicket: WinningNumberListItem = {
  id: 11,
  customer_id: null,
  number: 1,
  year: 2025,
  created_at: '2025-11-01T10:00:00Z',
  claim_url:
    'https://tombola.example.org/kunde/test-org/claim/aaaaaaaa-0000-0000-0000-000000000001?number=1',
  customer_name: null,
  customer_data_origin: null,
  late_claimed_at: null,
}

const assignedTicket: WinningNumberListItem = {
  ...blankTicket,
  id: 12,
  customer_id: 5,
  number: 2,
  claim_url:
    'https://tombola.example.org/kunde/test-org/claim/bbbbbbbb-0000-0000-0000-000000000002?number=2',
  customer_name: 'Ada Lovelace',
  customer_data_origin: 'organizer',
}

/** Waits until EntityList's loading spinner is gone. */
async function waitForSpinner() {
  await waitFor(() => expect(document.querySelector('.ant-spin-spinning')).toBeNull())
}

describe('TicketList', () => {
  const listRequests: URL[] = []

  beforeAll(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    })
  })

  beforeEach(() => {
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    listRequests.length = 0
    URL.createObjectURL = vi.fn(() => 'blob:qr-preview')
    URL.revokeObjectURL = vi.fn()
    server.use(
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2025, updated_at: '2025-01-01T00:00:00Z' })
      ),
      http.get('*/api/customers/winning-numbers', ({ request }) => {
        const url = new URL(request.url)
        listRequests.push(url)
        const status = url.searchParams.get('status')
        const tickets =
          status === 'unassigned'
            ? [blankTicket]
            : status === 'assigned'
              ? [assignedTicket]
              : [blankTicket, assignedTicket]
        return HttpResponse.json({
          winning_numbers: tickets,
          total: tickets.length,
          page: 1,
          per_page: 50,
          total_pages: 1,
        })
      })
    )
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('lists blank and assigned tickets with their status', async () => {
    render(<TicketList />, { wrapper: wrapperFor(baseUser) })

    await screen.findByText('Ada Lovelace')
    await waitForSpinner()

    const blankRow = screen
      .getAllByText('Frei')
      .find((el) => el.closest('tr'))
      ?.closest('tr')
    expect(blankRow).toBeTruthy()
    expect(within(blankRow!).getByText('1')).toBeInTheDocument()
    expect(
      within(screen.getByText('Ada Lovelace').closest('tr')!).getByText('Zugewiesen')
    ).toBeInTheDocument()
  })

  it.each([false, true])('marks a ticket claimed after the draw (mobile: %s)', async (isMobile) => {
    mockUseIsMobile.mockReturnValue({ isMobile, isTablet: false })
    server.use(
      http.get('*/api/customers/winning-numbers', () =>
        HttpResponse.json({
          winning_numbers: [
            assignedTicket,
            {
              ...assignedTicket,
              id: 13,
              number: 3,
              customer_name: 'Grace Hopper',
              late_claimed_at: '2025-12-20T12:00:00+00:00',
            },
          ],
          total: 2,
          page: 1,
          per_page: 50,
          total_pages: 1,
        })
      )
    )
    render(<TicketList />, { wrapper: wrapperFor(baseUser) })
    await screen.findByText('Grace Hopper')
    await waitForSpinner()

    const marker = screen.getByText(/Nach der Ziehung eingelöst: .*2025/)
    expect(marker.closest(isMobile ? '.ant-card' : 'tr')).toHaveTextContent('Grace Hopper')
  })

  it.each([false, true])(
    'shows the origin of the customer data, but none for a blank ticket (mobile: %s)',
    async (isMobile) => {
      mockUseIsMobile.mockReturnValue({ isMobile, isTablet: false })
      render(<TicketList />, { wrapper: wrapperFor(baseUser) })
      await screen.findByText('Ada Lovelace')
      await waitForSpinner()

      const tag = screen.getByText('Daten vom Veranstalter')
      expect(tag.closest(isMobile ? '.ant-card' : 'tr')).toHaveTextContent('Ada Lovelace')
      expect(screen.queryByText('Herkunft der Daten unbekannt')).not.toBeInTheDocument()
    }
  )

  it('sends the status filter to the backend', async () => {
    render(<TicketList />, { wrapper: wrapperFor(baseUser) })
    await screen.findByText('Ada Lovelace')
    await waitForSpinner()

    fireEvent.click(screen.getByText('Frei', { selector: '.ant-segmented-item-label' }))

    await waitFor(() => expect(screen.queryByText('Ada Lovelace')).not.toBeInTheDocument())
    await waitForSpinner()
    expect(listRequests.at(-1)?.searchParams.get('status')).toBe('unassigned')
  })

  it('opens a QR preview loaded from the backend', async () => {
    let previewParams: URLSearchParams | null = null
    server.use(
      http.get('*/api/customers/winning-numbers/11/qr', ({ request }) => {
        previewParams = new URL(request.url).searchParams
        return new HttpResponse(new Uint8Array([137, 80, 78, 71]), {
          headers: { 'Content-Type': 'image/png' },
        })
      })
    )
    render(<TicketList />, { wrapper: wrapperFor(baseUser) })
    await screen.findByText('Ada Lovelace')
    await waitForSpinner()

    const blankRow = screen
      .getAllByText('Frei')
      .find((el) => el.closest('tr'))!
      .closest('tr')!
    fireEvent.click(within(blankRow).getByRole('button', { name: 'QR-Code anzeigen' }))

    expect(await screen.findByText('QR-Code für Los 1 (2025)')).toBeInTheDocument()
    const image = await screen.findByAltText('QR-Code für Los 1')
    expect(image).toHaveAttribute('src', 'blob:qr-preview')
    expect(previewParams!.get('format')).toBe('png')
    expect(previewParams!.get('download')).toBe('0')
  })

  it('shows the translated backend error when a QR download fails', async () => {
    server.use(
      http.get('*/api/customers/winning-numbers/11/qr', () =>
        HttpResponse.json(
          {
            error: 'PUBLIC_APP_BASE_URL is not configured',
            error_code: 'export.public_base_url_not_configured',
          },
          { status: 400 }
        )
      )
    )
    render(<TicketList />, { wrapper: wrapperFor(baseUser) })
    await screen.findByText('Ada Lovelace')
    await waitForSpinner()

    const blankRow = screen
      .getAllByText('Frei')
      .find((el) => el.closest('tr'))!
      .closest('tr')!
    fireEvent.click(within(blankRow).getByRole('button', { name: 'QR-Code als PNG herunterladen' }))

    expect(
      await screen.findByText(
        'Die öffentliche Basis-URL ist nicht für den Produktivbetrieb konfiguriert. Bitte wende dich an die Administration.'
      )
    ).toBeInTheDocument()
  })

  it('generates blank tickets and reloads the list', async () => {
    let bulkBody: unknown = null
    server.use(
      http.post('*/api/customers/winning-numbers/bulk', async ({ request }) => {
        bulkBody = await request.json()
        return HttpResponse.json({ created: 25 }, { status: 201 })
      })
    )
    render(<TicketList />, { wrapper: wrapperFor(baseUser) })
    await screen.findByText('Ada Lovelace')
    await waitForSpinner()
    const requestsBefore = listRequests.length

    fireEvent.click(screen.getByRole('button', { name: /Leere Lose generieren/ }))
    const dialog = await screen.findByRole('dialog')
    fireEvent.change(within(dialog).getByRole('spinbutton'), { target: { value: '25' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Generieren' }))

    expect(await screen.findByText('25 Lose wurden generiert.')).toBeInTheDocument()
    expect(bulkBody).toEqual({
      year: Number(listRequests.at(-1)?.searchParams.get('year')),
      count: 25,
    })
    await waitFor(() => expect(listRequests.length).toBeGreaterThan(requestsBefore))
    await waitForSpinner()
  })

  it('explains the row actions and the claim link with help tooltips (AT-298)', async () => {
    render(<TicketList />, { wrapper: wrapperFor(baseUser) })
    await screen.findByText('Ada Lovelace')
    await waitForSpinner()

    await userEvent.hover(screen.getAllByRole('button', { name: 'QR-Code anzeigen' })[0])
    expect(await screen.findByRole('tooltip')).toHaveTextContent(
      i18n.t('help.tickets.showQr', { ns: 'shared' })
    )
    expect(
      screen.getByRole('button', {
        description: i18n.t('help.tickets.claimUrl', { ns: 'shared' }),
      })
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { description: i18n.t('help.tickets.status', { ns: 'shared' }) })
    ).toBeInTheDocument()
  })

  it('warns in the bulk dialog that generation is one-off and irreversible (AT-298)', async () => {
    render(<TicketList />, { wrapper: wrapperFor(baseUser) })
    await screen.findByText('Ada Lovelace')
    await waitForSpinner()

    fireEvent.click(screen.getByRole('button', { name: /Leere Lose generieren/ }))
    const dialog = await screen.findByRole('dialog')
    const info = within(dialog).getByRole('button', {
      description: i18n.t('help.tickets.bulkCount', { ns: 'shared' }),
    })
    await userEvent.hover(info)
    expect(await screen.findByRole('tooltip')).toHaveTextContent(/nicht rückgängig/)
  })

  it('hides the Excel and ZIP downloads without the reports permission', async () => {
    render(<TicketList />, {
      wrapper: wrapperFor({ ...baseUser, permissions: ['customers:read', 'customers:write'] }),
    })
    await screen.findByText('Ada Lovelace')
    await waitForSpinner()

    expect(screen.getByRole('button', { name: /Leere Lose generieren/ })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Druckerei-Export/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Alle QR-Codes/ })).not.toBeInTheDocument()
  })

  it('hides the Excel and ZIP downloads without customers:write', async () => {
    render(<TicketList />, {
      wrapper: wrapperFor({ ...baseUser, permissions: ['customers:read', 'reports:read'] }),
    })
    await screen.findByText('Ada Lovelace')
    await waitForSpinner()

    expect(screen.queryByRole('button', { name: /Druckerei-Export/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Alle QR-Codes/ })).not.toBeInTheDocument()
  })

  it('renders tickets as cards on mobile and expands to show the claim URL', async () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    render(<TicketList />, { wrapper: wrapperFor(baseUser) })

    await screen.findByText('Ada Lovelace')
    await waitForSpinner()
    expect(document.querySelector('.ant-table')).not.toBeInTheDocument()
    expect(screen.queryByText(assignedTicket.claim_url)).not.toBeInTheDocument()

    fireEvent.click(screen.getByText('Ada Lovelace'))
    await waitFor(() => expect(screen.getByText(assignedTicket.claim_url)).toBeInTheDocument())
  })
})
