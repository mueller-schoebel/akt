import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { App } from 'antd'
import { useIsMobile } from '@shared/hooks'
import { DonatorList } from './DonatorList'
import donatorService from '@shared/services/donator/donatorService'
import type { Donator } from '@shared/types/donator'
import { StaticAuthProvider } from '@/tests/staticAuth'
import { userWithGrants } from '@/tests/staticAuthUsers'

vi.mock('@shared/hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@shared/hooks')>()
  return { ...actual, useIsMobile: vi.fn() }
})

const mockUseIsMobile = vi.mocked(useIsMobile)

/**
 * Wraps DonatorList with the antd App context it needs for App.useApp() (via EntityList).
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <App>
      <StaticAuthProvider>{children}</StaticAuthProvider>
    </App>
  )
}

const mockDonators: Donator[] = [
  {
    id: 1,
    name: 'Firma 1',
    email: 'firma1@example.com',
    website_url: 'https://firma1.example.de',
    has_logo: false,
    raffle_items_on_single_day: false,
    created_at: '2025-01-01',
    updated_at: '2025-01-01',
  },
]

/**
 * Registers the default MSW handler for GET /api/donators, backing EntityList's data fetch.
 */
function mockDonatorsList() {
  server.use(
    http.get('*/api/donators', () =>
      HttpResponse.json({
        donators: mockDonators,
        total: mockDonators.length,
        page: 1,
        per_page: 10,
        total_pages: 1,
      })
    )
  )
}

/**
 * Waits for EntityList's loading spinner to disappear, per AGENTS.md testing conventions.
 */
async function waitForSpinnerToFinish() {
  await waitFor(() => {
    expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
  })
}

describe('DonatorList', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    mockDonatorsList()
  })

  it('keeps the import button hidden when the xlsx-import status check rejects (fail-closed)', async () => {
    server.use(
      http.get('*/api/donators/import/status', () => new HttpResponse(null, { status: 403 }))
    )

    render(
      <TestWrapper>
        <DonatorList />
      </TestWrapper>
    )

    await waitForSpinnerToFinish()
    await waitFor(() => {
      expect(screen.getByText('Firma 1')).toBeInTheDocument()
    })

    expect(screen.queryByText('Aus Excel importieren')).not.toBeInTheDocument()
  })

  it('shows the list but no write actions to a read-only donors user (AT-353)', async () => {
    server.use(http.get('*/api/donators/import/status', () => HttpResponse.json({ enabled: true })))

    render(
      <App>
        <StaticAuthProvider user={userWithGrants(['donors:read'])}>
          <DonatorList />
        </StaticAuthProvider>
      </App>
    )

    await waitForSpinnerToFinish()
    const row = (await screen.findByText('Firma 1')).closest('tr')!
    expect(within(row).queryByRole('button', { name: 'Bearbeiten' })).not.toBeInTheDocument()
    expect(within(row).queryByRole('button', { name: 'Löschen' })).not.toBeInTheDocument()
    expect(
      within(row).getByRole('button', { name: 'Personenbezogene Daten exportieren (DSGVO)' })
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Neuer/ })).not.toBeInTheDocument()
    expect(screen.queryByText('Aus Excel importieren')).not.toBeInTheDocument()
  })

  it('explains why a donor with prizes cannot be deleted', async () => {
    server.use(
      http.delete('*/api/donators/1', () =>
        HttpResponse.json(
          { error_code: 'donator.has_items', message: 'raw backend message' },
          { status: 409 }
        )
      )
    )
    render(
      <TestWrapper>
        <DonatorList />
      </TestWrapper>
    )

    await waitForSpinnerToFinish()
    const row = (await screen.findByText('Firma 1')).closest('tr')!
    fireEvent.click(within(row).getByRole('button', { name: 'Löschen' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Ja' }))

    expect(await screen.findByText(/hat noch Preise und kann deshalb nicht/)).toBeInTheDocument()
    expect(screen.queryByText('raw backend message')).not.toBeInTheDocument()
  })

  it('offers the personal-data export action on every donator row', async () => {
    render(
      <TestWrapper>
        <DonatorList />
      </TestWrapper>
    )

    await waitForSpinnerToFinish()
    const row = (await screen.findByText('Firma 1')).closest('tr')!
    expect(
      within(row).getByRole('button', { name: 'Personenbezogene Daten exportieren (DSGVO)' })
    ).toBeInTheDocument()
  })

  it('renders a logo thumbnail column with an icon placeholder when no logo', async () => {
    render(
      <TestWrapper>
        <DonatorList />
      </TestWrapper>
    )

    await waitForSpinnerToFinish()
    await waitFor(() => {
      expect(screen.getByText('Firma 1')).toBeInTheDocument()
    })

    expect(screen.getByLabelText('shop')).toBeInTheDocument()
  })

  it('renders the website as an external link without the protocol', async () => {
    render(
      <TestWrapper>
        <DonatorList />
      </TestWrapper>
    )

    await waitForSpinnerToFinish()
    const link = await screen.findByRole('link', { name: 'firma1.example.de' })
    expect(link).toHaveAttribute('href', 'https://firma1.example.de')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  })

  it.each([
    ['desktop', false],
    ['mobile', true],
  ])(
    'shows an unsafe stored website as plain text, never as a link (%s, audit F-15)',
    async (_label, isMobile) => {
      mockUseIsMobile.mockReturnValue({ isMobile, isTablet: false })
      server.use(
        http.get('*/api/donators', () =>
          HttpResponse.json({
            donators: [{ ...mockDonators[0], website_url: 'javascript:alert(1)' }],
            total: 1,
            page: 1,
            per_page: 10,
            total_pages: 1,
          })
        )
      )

      render(
        <TestWrapper>
          <DonatorList />
        </TestWrapper>
      )

      await waitFor(() => expect(screen.getByText('Firma 1')).toBeInTheDocument())
      await waitForSpinnerToFinish()
      if (isMobile) fireEvent.click(screen.getByText('Firma 1'))
      await waitFor(() =>
        expect(screen.getAllByText('javascript:alert(1)').length).toBeGreaterThan(0)
      )
      expect(document.querySelector('a[href^="javascript"]')).not.toBeInTheDocument()
      expect(screen.queryByRole('link', { name: 'javascript:alert(1)' })).not.toBeInTheDocument()
    }
  )

  it('shows the import button once the org-readable xlsx-import status resolves true', async () => {
    server.use(http.get('*/api/donators/import/status', () => HttpResponse.json({ enabled: true })))

    render(
      <TestWrapper>
        <DonatorList />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(screen.getByText('Aus Excel importieren')).toBeInTheDocument()
    })
  })

  it('reloads the donator list after ImportDonatorsModal reports a successful import', async () => {
    server.use(
      http.get('*/api/donators/import/status', () => HttpResponse.json({ enabled: true })),
      http.post('*/api/donators/import/preview', () =>
        HttpResponse.json({
          donors: [
            {
              name: 'Firma 2',
              email: null,
              notes: null,
              items: [
                {
                  name: 'Buch',
                  quantity: 1,
                  unit_price: 5,
                  notes: '',
                  raffle_start_day: 1,
                  raffle_end_day: 24,
                  value_missing: false,
                  quantity_missing: false,
                  merged_row_count: 1,
                },
              ],
            },
          ],
        })
      ),
      http.post('*/api/donators/import/commit', () =>
        HttpResponse.json({ donators_created: 1, items_created: 1 })
      )
    )

    const getAllDonatorsSpy = vi.spyOn(donatorService, 'getAllDonators')

    render(
      <TestWrapper>
        <DonatorList />
      </TestWrapper>
    )

    await waitForSpinnerToFinish()
    await waitFor(() => {
      expect(screen.getByText('Aus Excel importieren')).toBeInTheDocument()
    })

    const initialCallCount = getAllDonatorsSpy.mock.calls.length

    fireEvent.click(screen.getByText('Aus Excel importieren'))

    const file = new File(['dummy'], 'import.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    })
    await userEvent.upload(screen.getByTestId('import-file-input'), file)
    fireEvent.click(screen.getByText('Vorschau anzeigen'))
    await waitFor(() => expect(screen.getByText('Firma 2')).toBeInTheDocument())

    fireEvent.click(screen.getByText('Importieren'))

    await waitFor(() => {
      expect(getAllDonatorsSpy.mock.calls.length).toBeGreaterThan(initialCallCount)
    })

    await waitForSpinnerToFinish()
  })

  it('renders donators as cards on mobile with the full name and website, and expands for details', async () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    server.use(
      http.get('*/api/donators', () =>
        HttpResponse.json({
          donators: [
            { ...mockDonators[0], name: 'Blumenladen Müller GmbH', notes: 'Nur vormittags' },
          ],
          total: 1,
          page: 1,
          per_page: 10,
          total_pages: 1,
        })
      )
    )

    render(
      <TestWrapper>
        <DonatorList />
      </TestWrapper>
    )

    await waitFor(() => expect(screen.getByText('Blumenladen Müller GmbH')).toBeInTheDocument())
    expect(document.querySelector('.ant-table')).not.toBeInTheDocument()
    expect(screen.getByText('firma1.example.de')).toBeInTheDocument()
    expect(screen.queryByText('Nur vormittags')).not.toBeInTheDocument()

    const fabs = screen.getAllByRole('button', { name: /neu/i })
    expect(fabs.some((b) => b.classList.contains('ant-float-btn'))).toBe(true)

    fireEvent.click(screen.getByText('Blumenladen Müller GmbH'))
    await waitFor(() => expect(screen.getByText('Nur vormittags')).toBeInTheDocument())
  })
})
