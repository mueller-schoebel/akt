import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { server } from '@/tests/mswServer'
import { AuthContext } from '@shared/context/AuthContext'
import type { AuthContextType, User } from '@shared/types'
import { OrganizationSettingsScreen } from './OrganizationSettingsScreen'

const baseUser: User = {
  id: 1,
  username: 'admin',
  email: 'admin@example.com',
  role: 'admin',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'org-1',
  permissions: [],
  currency: 'EUR',
}

/**
 * Builds a minimal auth context value for `user`, with a spy for
 * `refreshProfile` so tests can assert it was called after a save.
 * @param user - The logged-in user.
 * @param refreshProfile - Spy used as the context's `refreshProfile`.
 * @returns The context value.
 */
function authValue(user: User, refreshProfile: () => Promise<void>): AuthContextType {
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
    refreshProfile,
  }
}

/**
 * Creates a test wrapper with i18n, antd App, and auth context.
 * @param user - The logged-in user.
 * @param refreshProfile - Spy used as the context's `refreshProfile`.
 * @returns The wrapper component.
 */
function wrapperFor(user: User, refreshProfile: () => Promise<void>) {
  return function TestWrapper({ children }: { children: ReactNode }) {
    return (
      <I18nextProvider i18n={i18n}>
        <App>
          <AuthContext.Provider value={authValue(user, refreshProfile)}>
            {children}
          </AuthContext.Provider>
        </App>
      </I18nextProvider>
    )
  }
}

describe('OrganizationSettingsScreen', () => {
  it('explains the currency setting and previews the amount format', () => {
    render(<OrganizationSettingsScreen />, {
      wrapper: wrapperFor(baseUser, vi.fn().mockResolvedValue(undefined)),
    })

    expect(screen.getByText(/in der gesamten Organisation angezeigt/)).toBeInTheDocument()
    expect(screen.getByText(/Vorschau: 1\.234,50\s€/)).toBeInTheDocument()
  })

  it('shows the current currency and saves a new one', async () => {
    let capturedBody: Record<string, unknown> | null = null
    server.use(
      http.put('*/api/organizations/me/currency', async ({ request }) => {
        capturedBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({
          success: true,
          data: { currency: 'USD' },
          message: 'Currency updated successfully',
          timestamp: new Date().toISOString(),
        })
      })
    )
    const refreshProfile = vi.fn().mockResolvedValue(undefined)

    render(<OrganizationSettingsScreen />, { wrapper: wrapperFor(baseUser, refreshProfile) })

    expect(screen.getByText('EUR')).toBeInTheDocument()

    const select = screen.getByLabelText('Währung')
    fireEvent.mouseDown(select)
    fireEvent.change(select, { target: { value: 'USD' } })
    const option = await screen.findByTitle('USD')
    fireEvent.click(option)

    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }))

    await waitFor(() => {
      expect(screen.getByText('Währung gespeichert')).toBeInTheDocument()
    })
    expect(capturedBody).toEqual({ currency: 'USD' })
    expect(refreshProfile).toHaveBeenCalled()
  })

  it('shows a translated error message on failure', async () => {
    server.use(
      http.put('*/api/organizations/me/currency', () =>
        HttpResponse.json({ error_code: 'organization.invalid_currency' }, { status: 400 })
      )
    )
    const refreshProfile = vi.fn().mockResolvedValue(undefined)

    render(<OrganizationSettingsScreen />, { wrapper: wrapperFor(baseUser, refreshProfile) })

    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }))

    await waitFor(() => {
      expect(screen.getByText('Ungültiger Währungscode')).toBeInTheDocument()
    })
    expect(refreshProfile).not.toHaveBeenCalled()
  })
})
