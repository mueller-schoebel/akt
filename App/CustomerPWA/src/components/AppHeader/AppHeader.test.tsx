/**
 * AppHeader tests.
 */

import { describe, it, expect } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse } from 'msw'
import { server } from '../../tests/mswServer'
import i18n from '../../i18n/i18n'
import { AppHeader } from './AppHeader'
import { getAuthSession, setAuthSession } from '../../utils/authSession'

/**
 * Renders the current route's path, so tests can assert where navigation landed.
 * @returns A div containing the current pathname.
 */
function CurrentPath() {
  const location = useLocation()
  return <div data-testid="current-path">{location.pathname}</div>
}

/**
 * Renders {@link AppHeader} at the given route.
 * @param path - The initial route to render at.
 * @returns The render result from Testing Library.
 */
function renderHeader(path: string) {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={[path]}>
        <AppHeader />
      </MemoryRouter>
    </I18nextProvider>
  )
}

/**
 * Like {@link renderHeader}, but also renders the current path so tests can
 * assert on where navigation landed.
 * @param path - The initial route to render at.
 * @returns The render result from Testing Library.
 */
function renderHeaderWithLocation(path: string) {
  return render(
    <I18nextProvider i18n={i18n}>
      <MemoryRouter initialEntries={[path]}>
        <AppHeader />
        <CurrentPath />
      </MemoryRouter>
    </I18nextProvider>
  )
}

describe('AppHeader', () => {
  it('renders nothing outside an org-scoped route', () => {
    const { container } = renderHeader('/some/other/path')

    expect(container).toBeEmptyDOMElement()
  })

  it('shows the app name first, then swaps in the organization name', async () => {
    server.use(
      http.get('*/api/public/customer-portal/organization/test-org', () =>
        HttpResponse.json({ name: 'Gewerbeverein Musterstadt', slug: 'test-org' })
      )
    )

    renderHeader('/kunde/test-org')

    expect(screen.getByText('Adventskalender')).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getByText('Gewerbeverein Musterstadt')).toBeInTheDocument()
    })
  })

  it('keeps a usable header when the organization lookup fails', async () => {
    server.use(
      http.get('*/api/public/customer-portal/organization/test-org', () =>
        HttpResponse.json({ error_code: 'organization.not_found' }, { status: 404 })
      )
    )

    renderHeader('/kunde/test-org')

    await waitFor(() => {
      expect(screen.getByText('Adventskalender')).toBeInTheDocument()
    })
  })

  it('renders no switcher trigger when logged out', () => {
    renderHeader('/kunde/test-org')

    expect(
      screen.queryByRole('button', { name: /test-org|Adventskalender/i })
    ).not.toBeInTheDocument()
  })

  it('renders a global logout header when logged in with no org context, and logs out server-side', async () => {
    setAuthSession('test-token', 'buyer@example.com')
    document.cookie = 'customer_csrf_refresh_token=csrf-1; Path=/'
    let logoutHeaders: Headers | null = null
    server.use(
      http.post('*/api/public/customer-portal/account/session/logout', ({ request }) => {
        logoutHeaders = request.headers
        return HttpResponse.json({ message: 'Logout successful' })
      })
    )

    const { container } = renderHeader('/some/other/path')

    expect(screen.getByText('buyer@example.com')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Abmelden' }))

    await waitFor(() => expect(container).toBeEmptyDOMElement())
    expect(getAuthSession().accessToken).toBeNull()
    await waitFor(() => expect(logoutHeaders).not.toBeNull())
    expect(logoutHeaders!.get('Authorization')).toBe('Bearer test-token')
    expect(logoutHeaders!.get('X-CSRF-TOKEN')).toBe('csrf-1')
  })

  it('shows a hint when the logout could not reach the server', async () => {
    setAuthSession('test-token', 'buyer@example.com')
    server.use(
      http.post('*/api/public/customer-portal/account/session/logout', () => HttpResponse.error())
    )

    renderHeader('/some/other/path')
    fireEvent.click(screen.getByRole('button', { name: 'Abmelden' }))

    expect(
      await screen.findByText(/Die Abmeldung konnte den Server nicht erreichen/)
    ).toBeInTheDocument()
  })

  it('opens the switcher on tap when logged in, and navigates on selection', async () => {
    setAuthSession('test-token')
    server.use(
      http.get('*/api/public/customer-portal/organization/falken04', () =>
        HttpResponse.json({ name: 'Sportverein Falken 04', slug: 'falken04' })
      ),
      http.get('*/api/public/customer-portal/account/organizations', () =>
        HttpResponse.json([
          { name: 'Sportverein Falken 04', slug: 'falken04', claim_count: 3 },
          { name: 'Weihnachtsmarkt Altstadt', slug: 'altstadt-markt', claim_count: 1 },
        ])
      )
    )

    renderHeaderWithLocation('/kunde/falken04/konto')

    const trigger = await screen.findByRole('button', { name: /Sportverein Falken 04/ })
    fireEvent.click(trigger)

    await waitFor(() => {
      expect(screen.getByText('Weihnachtsmarkt Altstadt')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByText('Weihnachtsmarkt Altstadt'))

    await waitFor(() => {
      expect(screen.queryByText('Weihnachtsmarkt Altstadt')).not.toBeInTheDocument()
    })

    // Selecting an org must preserve the current tab ("konto"), not just
    // navigate to the new org's calendar root.
    expect(screen.getByTestId('current-path')).toHaveTextContent('/kunde/altstadt-markt/konto')

    localStorage.clear()
  })
})
