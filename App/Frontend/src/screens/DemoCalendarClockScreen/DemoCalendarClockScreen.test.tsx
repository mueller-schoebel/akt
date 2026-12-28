import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { DemoCalendarClockScreen } from './DemoCalendarClockScreen'

// The year selector shows another year on purpose: the clock must ignore it.
vi.mock('@shared/context', () => ({
  useYear: () => ({ currentYear: 1999, setYear: vi.fn(), isLoading: false }),
}))

/**
 * Test wrapper providing the i18n and Ant Design `App` context the screen needs.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

const CLOCK_URL = '*/api/admin/customer-portal/calendar-clock'

/**
 * Pinned "now" for every test in this file. The grid marks the real current day
 * and renames that cell ("11. Dezember, heutiges echtes Datum"), so an exact-name
 * lookup of that day would fail on the matching real date. The "marks the real
 * current day" test relies on this being 7 December.
 */
const YEAR = new Date().getFullYear()
const PINNED_NOW = new Date(YEAR, 11, 7, 12)

describe('DemoCalendarClockScreen', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'], now: PINNED_NOW })
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('shows the currently stored simulated day', async () => {
    server.use(
      http.get('*/api/admin/customer-portal/calendar-clock', () =>
        HttpResponse.json({ simulated_date: `${YEAR}-12-10` })
      )
    )

    render(<DemoCalendarClockScreen />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByRole('button', { name: '10. Dezember' })).toHaveAttribute(
        'aria-pressed',
        'true'
      )
    })
    expect(screen.getByRole('button', { name: '11. Dezember' })).toHaveAttribute(
      'aria-pressed',
      'false'
    )
    expect(screen.getByRole('heading', { name: `10. Dezember ${YEAR}` })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Auf echtes Datum zurücksetzen' })).toBeEnabled()
  })

  it('shows the real-date state when no override is stored', async () => {
    server.use(
      http.get('*/api/admin/customer-portal/calendar-clock', () =>
        HttpResponse.json({ simulated_date: null })
      )
    )

    render(<DemoCalendarClockScreen />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByText('Es wird das echte Datum verwendet.')).toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: 'Auf echtes Datum zurücksetzen' })).toBeDisabled()
    expect(screen.getByText('Echtzeit')).toBeInTheDocument()
    expect(screen.getByText(/Betrifft nur diese Demo-Organisation/)).toBeInTheDocument()
  })

  it('shows the full stored date and selects no day when it is outside this December', async () => {
    server.use(
      http.get(CLOCK_URL, () => HttpResponse.json({ simulated_date: `${YEAR - 1}-11-10` }))
    )

    render(<DemoCalendarClockScreen />, { wrapper: TestWrapper })

    expect(
      await screen.findByRole('heading', { name: `10. November ${YEAR - 1}` })
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '10. Dezember' })).toHaveAttribute(
      'aria-pressed',
      'false'
    )
  })

  it('saves the new simulated date as soon as a day is selected', async () => {
    let capturedBody: { simulated_date: string | null } | null = null
    server.use(
      http.get('*/api/admin/customer-portal/calendar-clock', () =>
        HttpResponse.json({ simulated_date: null })
      ),
      http.put('*/api/admin/customer-portal/calendar-clock', async ({ request }) => {
        capturedBody = (await request.json()) as typeof capturedBody
        return HttpResponse.json({ simulated_date: `${YEAR}-12-15` })
      })
    )

    render(<DemoCalendarClockScreen />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByRole('button', { name: '15. Dezember' })).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: '15. Dezember' }))

    await waitFor(() => {
      expect(capturedBody).toEqual({ simulated_date: `${YEAR}-12-15` })
    })
    await waitFor(() => {
      expect(screen.getByRole('button', { name: '15. Dezember' })).toHaveAttribute(
        'aria-pressed',
        'true'
      )
    })
    expect(screen.getByText('Simulation aktiv')).toBeInTheDocument()
  })

  it('shows a translated error and keeps the previous state when saving fails', async () => {
    server.use(
      http.get(CLOCK_URL, () => HttpResponse.json({ simulated_date: `${YEAR}-12-10` })),
      http.put(CLOCK_URL, () =>
        HttpResponse.json({ error_code: 'validation_error' }, { status: 400 })
      )
    )

    render(<DemoCalendarClockScreen />, { wrapper: TestWrapper })
    await waitFor(() => {
      expect(screen.getByRole('button', { name: '10. Dezember' })).toHaveAttribute(
        'aria-pressed',
        'true'
      )
    })

    fireEvent.click(screen.getByRole('button', { name: '15. Dezember' }))

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '10. Dezember' })).toHaveAttribute(
      'aria-pressed',
      'true'
    )
  })

  it('shows an error when the status cannot be loaded', async () => {
    server.use(http.get(CLOCK_URL, () => HttpResponse.json({}, { status: 500 })))

    render(<DemoCalendarClockScreen />, { wrapper: TestWrapper })

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '1. Dezember' })).toHaveAttribute(
      'aria-pressed',
      'false'
    )
  })

  it('marks the real current day in the grid', async () => {
    server.use(http.get(CLOCK_URL, () => HttpResponse.json({ simulated_date: null })))

    render(<DemoCalendarClockScreen />, { wrapper: TestWrapper })

    expect(
      await screen.findByRole('button', { name: '7. Dezember, heutiges echtes Datum' })
    ).toBeInTheDocument()
    expect(screen.getByText(`7. Dezember ${YEAR}`)).toBeInTheDocument()
    expect(screen.getByText('Gestrichelt umrandet: heutiges echtes Datum')).toBeInTheDocument()
  })

  it('resets to the real date when the reset button is clicked', async () => {
    let capturedBody: { simulated_date: string | null } | null = null
    server.use(
      http.get('*/api/admin/customer-portal/calendar-clock', () =>
        HttpResponse.json({ simulated_date: `${YEAR}-12-10` })
      ),
      http.put('*/api/admin/customer-portal/calendar-clock', async ({ request }) => {
        capturedBody = (await request.json()) as typeof capturedBody
        return HttpResponse.json({ simulated_date: null })
      })
    )

    render(<DemoCalendarClockScreen />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(
        screen.getByRole('button', { name: 'Auf echtes Datum zurücksetzen' })
      ).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Auf echtes Datum zurücksetzen' }))

    await waitFor(() => {
      expect(capturedBody).toEqual({ simulated_date: null })
    })
    expect(screen.getByText('Es wird das echte Datum verwendet.')).toBeInTheDocument()
  })
})
