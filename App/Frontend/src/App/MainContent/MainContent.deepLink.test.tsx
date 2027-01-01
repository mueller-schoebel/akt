import { beforeEach, describe, expect, it } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { I18nextProvider } from 'react-i18next'
import { App as AntApp } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { seedRefreshSession } from '@/tests/sessionHelpers'
import i18n from '@shared/i18n/i18n'
import { apiService } from '@shared/services/api/apiService'
import { AuthProvider, AppProvider, ThemeProvider } from '@shared/context'
import { MainContent } from './MainContent'

const LINK = '/?view=customers&customers.tab=tickets&aktuelles_jahr=2024'

const orgUser = {
  id: 1,
  username: 'orguser',
  email: 'org@example.com',
  role: 'admin',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'org-uuid-1',
}

const renderApp = () =>
  render(
    <I18nextProvider i18n={i18n}>
      <AntApp>
        <AuthProvider>
          <AppProvider>
            <ThemeProvider>
              <MainContent />
            </ThemeProvider>
          </AppProvider>
        </AuthProvider>
      </AntApp>
    </I18nextProvider>
  )

const selectedTabs = () =>
  Array.from(document.querySelectorAll('[role="tab"][aria-selected="true"]')).map(
    (tab) => tab.textContent
  )

const signIn = async () => {
  fireEvent.change(
    await screen.findByPlaceholderText(
      i18n.t('auth.login.username_or_email_placeholder', { ns: 'shared' })
    ),
    { target: { value: 'orguser' } }
  )
  fireEvent.change(
    screen.getByPlaceholderText(i18n.t('auth.login.password_placeholder', { ns: 'shared' })),
    { target: { value: 'Secret-Password-1!' } }
  )
  fireEvent.submit(document.querySelector('form') as HTMLFormElement)
}

const useUser = (user: object) =>
  server.use(
    http.post('*/api/auth/login', () => HttpResponse.json({ access_token: 'token', user })),
    http.get('*/api/auth/profile', () => HttpResponse.json({ user }))
  )

describe('opening a shared link (#181)', () => {
  beforeEach(() => {
    window.history.replaceState({}, '', LINK)
    useUser(orgUser)
    server.use(
      http.get('*/api/expired', () => HttpResponse.json({ error: 'expired' }, { status: 401 }))
    )
  })

  it('shows the linked view after logging in', async () => {
    renderApp()
    await signIn()

    await waitFor(
      () => expect(selectedTabs()).toEqual(['Kunden', expect.stringContaining('Los')]),
      {
        timeout: 10000,
      }
    )
    const params = new URLSearchParams(window.location.search)
    expect(params.get('view')).toBe('customers')
    expect(params.get('customers.tab')).toBe('tickets')
    expect(params.get('aktuelles_jahr')).toBe('2024')
  })

  it('prefers the linked year over the stored one', async () => {
    localStorage.setItem('tombola_current_year', '2022')
    seedRefreshSession()
    renderApp()

    await waitFor(() => expect(selectedTabs()).toContain('Kunden'), { timeout: 10000 })
    fireEvent.click(screen.getByRole('button', { name: 'Menü' }))
    expect(await screen.findByTitle('2024')).toBeInTheDocument()
  })

  it('does not show a view the recipient has no permission for', async () => {
    useUser({ ...orgUser, role: 'user', permissions: [] })
    renderApp()
    await signIn()

    await waitFor(() => expect(selectedTabs()).toEqual(['Home']), { timeout: 10000 })
    expect(new URLSearchParams(window.location.search).has('view')).toBe(false)
  })

  it('keeps the view when the session expires and shows it again after signing in', async () => {
    seedRefreshSession()
    let restored = false
    server.use(
      // The first refresh restores the session, every later one proves it dead.
      http.post('*/api/auth/refresh', () => {
        if (restored) return HttpResponse.json({ error: 'expired' }, { status: 401 })
        restored = true
        return HttpResponse.json({ access_token: 'token' })
      })
    )
    renderApp()
    await waitFor(() => expect(selectedTabs()).toContain('Kunden'), { timeout: 10000 })
    const linked = window.location.search

    await expect(apiService.get('/api/expired')).rejects.toBeDefined()

    await screen.findByPlaceholderText(i18n.t('auth.login.password_placeholder', { ns: 'shared' }))
    expect(window.location.search).toBe(linked)
    await signIn()
    await waitFor(() => expect(selectedTabs()).toContain('Kunden'), { timeout: 10000 })
    expect(window.location.search).toBe(linked)
  })

  it('drops the view on a manual sign-out', async () => {
    seedRefreshSession()
    renderApp()
    await waitFor(() => expect(selectedTabs()).toContain('Kunden'), { timeout: 10000 })

    fireEvent.click(screen.getByRole('button', { name: 'Menü' }))
    fireEvent.click(await screen.findByText('Abmelden'))
    fireEvent.click(await screen.findByRole('button', { name: 'Ja' }))

    await waitFor(() => expect(window.location.search).toBe(''))
  })
})
