/**
 * PublicCalendarScreen tests.
 */

import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { MemoryRouter } from 'react-router-dom'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import i18n from '../../i18n/i18n'
import { PublicCalendarScreen } from './PublicCalendarScreen'

function renderScreen() {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={['/kunde/test-org']}>
        <PublicCalendarScreen />
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('PublicCalendarScreen', () => {
  beforeEach(() => {
    window.history.pushState({}, '', '/kunde/test-org')
    localStorage.clear()
  })

  it('renders locked and open doors from the API response', async () => {
    server.use(
      http.get(
        `*/api/public/customer-portal/calendar/test-org`,
        () =>
          HttpResponse.json([
            {
              day: 1,
              locked: false,
              prizes: [
                {
                  sponsor_name: 'Bäckerei Müller',
                  item_name: 'Adventskranz',
                  winning_number: 7,
                },
              ],
            },
            { day: 2, locked: true },
          ])
      )
    )

    renderScreen()

    await waitFor(() => {
      expect(screen.getByTestId('door-1')).toBeEnabled()
    })
    expect(screen.getByTestId('door-2')).toBeDisabled()

    fireEvent.click(screen.getByTestId('door-1'))

    expect(screen.getByText(/Adventskranz/)).toBeInTheDocument()
    expect(screen.getByText(/Bäckerei Müller/)).toBeInTheDocument()
  })

  it('shows a translated error message on a 404, never the raw backend message', async () => {
    server.use(
      http.get(
        `*/api/public/customer-portal/calendar/test-org`,
        () =>
          HttpResponse.json(
            {
              error: 'not found',
              message: 'No organization found for slug test-org',
              error_code: 'organization.not_found',
            },
            { status: 404 }
          )
      )
    )

    renderScreen()

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Diese Veranstaltung wurde nicht gefunden.')
    })
    expect(screen.queryByText(/No organization found for slug/)).not.toBeInTheDocument()
  })

  it('shows a gift marker on a prize whose winning number is watched', async () => {
    server.use(
      http.get(`*/api/public/customer-portal/calendar/test-org`, () =>
        HttpResponse.json([
          {
            day: 1,
            locked: false,
            prizes: [{ sponsor_name: 'Bäckerei Müller', item_name: 'Adventskranz', winning_number: 42 }],
          },
          {
            day: 2,
            locked: false,
            prizes: [{ sponsor_name: 'Buchhandlung Schmidt', item_name: 'Gutschein', winning_number: 43 }],
          },
        ])
      )
    )

    renderScreen()

    await waitFor(() => {
      expect(screen.getByTestId('door-1')).toBeInTheDocument()
    })

    fireEvent.change(screen.getByRole('spinbutton'), { target: { value: '42' } })
    fireEvent.click(screen.getByRole('button', { name: /hinzufügen/i }))

    expect(
      within(screen.getByTestId('door-1')).getByLabelText('Dein beobachteter Gewinn')
    ).toBeInTheDocument()
    expect(
      within(screen.getByTestId('door-2')).queryByLabelText('Dein beobachteter Gewinn')
    ).toBeNull()
  })

  it('lists watched numbers with a remove button and removes one on click', async () => {
    server.use(
      http.get(`*/api/public/customer-portal/calendar/test-org`, () =>
        HttpResponse.json([
          {
            day: 1,
            locked: false,
            prizes: [{ sponsor_name: 'Bäckerei Müller', item_name: 'Adventskranz', winning_number: 42 }],
          },
        ])
      )
    )

    renderScreen()

    await waitFor(() => {
      expect(screen.getByTestId('door-1')).toBeInTheDocument()
    })

    fireEvent.change(screen.getByRole('spinbutton'), { target: { value: '42' } })
    fireEvent.click(screen.getByRole('button', { name: /hinzufügen/i }))

    expect(screen.getByTestId('watched-number-42')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /nicht mehr beobachten/i }))

    expect(screen.queryByTestId('watched-number-42')).not.toBeInTheDocument()
  })

  it('renders the loading hero while calendar data is in-flight', () => {
    server.use(
      http.get(
        `*/api/public/customer-portal/calendar/test-org`,
        () => new Promise(() => {}) // never resolves
      )
    )

    renderScreen()

    expect(screen.getByTestId('today-door-loading')).toBeInTheDocument()
    expect(screen.getByText('Kalender wird geladen …')).toBeInTheDocument()
    expect(screen.getByTestId('loading-tree-svg')).toBeInTheDocument()
  })
})
