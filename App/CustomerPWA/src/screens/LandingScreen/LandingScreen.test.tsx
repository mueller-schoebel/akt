/**
 * LandingScreen tests.
 */

import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import i18n from '../../i18n/i18n'
import { LandingScreen } from './LandingScreen'
import { setAuthSession } from '../../utils/authSession'

function renderLanding() {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={['/some/unknown/path']}>
        <Routes>
          <Route path="*" element={<LandingScreen />} />
          <Route path="/kunde/:orgSlug" element={<div>Calendar Screen</div>} />
        </Routes>
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('LandingScreen', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('shows a fallback message with a login link when logged out', () => {
    renderLanding()

    expect(
      screen.getByText('Diesen Link kennen wir nicht. Hast du den QR-Code richtig gescannt?')
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Anmelden' })).toHaveAttribute('href', '/login')
  })

  it('shows an empty-state message when logged in with no linked orgs', async () => {
    setAuthSession('test-token')
    server.use(
      http.get('*/api/public/customer-portal/account/organizations', () => HttpResponse.json([]))
    )

    renderLanding()

    await waitFor(() => {
      expect(
        screen.getByText('Du hast noch nichts eingelöst. Scanne einen QR-Code, um loszulegen.')
      ).toBeInTheDocument()
    })
  })

  it('redirects automatically when logged in with exactly one linked org', async () => {
    setAuthSession('test-token')
    server.use(
      http.get('*/api/public/customer-portal/account/organizations', () =>
        HttpResponse.json([{ name: 'Sportverein Falken 04', slug: 'falken04', claim_count: 1 }])
      )
    )

    renderLanding()

    await waitFor(() => {
      expect(screen.getByText('Calendar Screen')).toBeInTheDocument()
    })
  })

  it('shows a picker when logged in with multiple linked orgs', async () => {
    setAuthSession('test-token')
    server.use(
      http.get('*/api/public/customer-portal/account/organizations', () =>
        HttpResponse.json([
          { name: 'Sportverein Falken 04', slug: 'falken04', claim_count: 1 },
          { name: 'Weihnachtsmarkt Altstadt', slug: 'altstadt-markt', claim_count: 0 },
        ])
      )
    )

    renderLanding()

    await waitFor(() => {
      expect(screen.getByText('Sportverein Falken 04')).toBeInTheDocument()
    })
    expect(screen.getByRole('link', { name: 'Sportverein Falken 04' })).toHaveAttribute(
      'href',
      '/kunde/falken04'
    )
    expect(screen.getByRole('link', { name: 'Weihnachtsmarkt Altstadt' })).toHaveAttribute(
      'href',
      '/kunde/altstadt-markt'
    )
  })
})
