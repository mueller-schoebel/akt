import { render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { http, HttpResponse } from 'msw'
import { I18nextProvider } from 'react-i18next'
import { MemoryRouter } from 'react-router-dom'
import { server } from './tests/mswServer'
import i18n from './i18n/i18n'
import App from './App'

describe('App', () => {
  it('renders the public calendar screen for the org in the URL', async () => {
    // PublicCalendarScreen still reads window.location.pathname directly
    // (unchanged since HAP-20) — MemoryRouter keeps its own in-memory
    // location and does NOT sync window.location the way a real
    // BrowserRouter does, so this still needs an explicit pushState.
    window.history.pushState({}, '', '/kunde/test-org')
    server.use(
      http.get(`*/api/public/customer-portal/calendar/test-org`, () =>
        HttpResponse.json([{ day: 1, locked: true }])
      )
    )

    render(
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={['/kunde/test-org']}>
          <App />
        </MemoryRouter>
      </I18nextProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('door-1')).toBeInTheDocument()
    })
  })

  it('renders the register screen at /kunde/:orgSlug/register', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={['/kunde/test-org/register']}>
          <App />
        </MemoryRouter>
      </I18nextProvider>
    )

    expect(screen.getByRole('heading', { name: /Konto erstellen/i })).toBeInTheDocument()
  })

  it('renders the login screen at /kunde/:orgSlug/login', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={['/kunde/test-org/login']}>
          <App />
        </MemoryRouter>
      </I18nextProvider>
    )

    expect(screen.getByRole('heading', { name: /Anmelden/i })).toBeInTheDocument()
  })

  it('renders the claim screen at /kunde/:orgSlug/claim/:secret', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={['/kunde/test-org/claim/the-secret']}>
          <App />
        </MemoryRouter>
      </I18nextProvider>
    )

    expect(screen.getByRole('heading', { name: /Gewinnnummer registrieren/i })).toBeInTheDocument()
  })

  it('shows the landing screen for an unmatched path instead of rendering nothing', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={['/some/unknown/path']}>
          <App />
        </MemoryRouter>
      </I18nextProvider>
    )

    expect(
      screen.getByText('Diesen Link kennen wir nicht. Hast du den QR-Code richtig gescannt?')
    ).toBeInTheDocument()
  })

  it('renders the register screen at the global /register (no orgSlug)', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={['/register']}>
          <App />
        </MemoryRouter>
      </I18nextProvider>
    )

    expect(screen.getByRole('heading', { name: /Konto erstellen/i })).toBeInTheDocument()
  })

  it('renders the login screen at the global /login (no orgSlug)', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <MemoryRouter initialEntries={['/login']}>
          <App />
        </MemoryRouter>
      </I18nextProvider>
    )

    expect(screen.getByRole('heading', { name: /Anmelden/i })).toBeInTheDocument()
  })
})
