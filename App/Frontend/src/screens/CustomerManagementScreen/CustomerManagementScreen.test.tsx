import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { AuthContext } from '@shared/context/AuthContext'
import type { AuthContextType, Principal, SuperAdminPrincipal, User } from '@shared/types'
import { CustomerManagementScreen } from './CustomerManagementScreen'

// The tab contents fetch data and need auth/year providers; this test only
// covers the tab structure, so both lists are stubbed.
vi.mock('./components', () => ({
  CustomerList: () => <div>customer-list</div>,
  TicketList: () => <div>ticket-list</div>,
}))

const baseUser: User = {
  id: 1,
  username: 'staff',
  email: 'staff@example.com',
  role: 'user',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'org-1',
  permissions: ['customers:write'],
}

/**
 * Wraps children in i18n and an auth context for `user`.
 * @param user - The logged-in principal.
 * @returns The wrapper component.
 */
function wrapperFor(user: Principal) {
  const value = { user, isAuthenticated: true, isSuperAdmin: false } as AuthContextType
  return function TestWrapper({ children }: { children: ReactNode }) {
    return (
      <I18nextProvider i18n={i18n}>
        <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
      </I18nextProvider>
    )
  }
}

describe('CustomerManagementScreen', () => {
  it('offers a customers tab and a tickets & QR codes tab', () => {
    render(<CustomerManagementScreen />, {
      wrapper: wrapperFor({ ...baseUser, pwa_enabled: true }),
    })

    expect(screen.getByRole('tab', { name: 'Kundenverwaltung' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Lose & QR-Codes' })).toBeInTheDocument()
    expect(screen.getByText('customer-list')).toBeInTheDocument()
  })

  it('shows the ticket list when the organization PWA is enabled', async () => {
    render(<CustomerManagementScreen />, {
      wrapper: wrapperFor({ ...baseUser, pwa_enabled: true }),
    })

    screen.getByRole('tab', { name: 'Lose & QR-Codes' }).click()

    expect(await screen.findByText('ticket-list')).toBeInTheDocument()
    expect(screen.queryByText(/PWA für diese Organisation nicht aktiviert/)).not.toBeInTheDocument()
  })

  it('replaces the ticket list with a note when the organization PWA is disabled', async () => {
    render(<CustomerManagementScreen />, {
      wrapper: wrapperFor({ ...baseUser, pwa_enabled: false }),
    })

    screen.getByRole('tab', { name: 'Lose & QR-Codes' }).click()

    expect(
      await screen.findByText(/PWA für diese Organisation nicht aktiviert/)
    ).toBeInTheDocument()
    expect(screen.queryByText('ticket-list')).not.toBeInTheDocument()
    // The customer tab (classic flow) is unaffected.
    expect(screen.getByText('customer-list')).toBeInTheDocument()
  })

  it('leaves the ticket list available when pwa_enabled is unknown', async () => {
    render(<CustomerManagementScreen />, { wrapper: wrapperFor(baseUser) })

    screen.getByRole('tab', { name: 'Lose & QR-Codes' }).click()

    expect(await screen.findByText('ticket-list')).toBeInTheDocument()
  })

  it('replaces the ticket list with a note for a user with only read access to customers', async () => {
    render(<CustomerManagementScreen />, {
      wrapper: wrapperFor({ ...baseUser, pwa_enabled: true, permissions: ['customers:read'] }),
    })

    screen.getByRole('tab', { name: 'Lose & QR-Codes' }).click()

    expect(
      await screen.findByText(/nur mit Schreibrecht auf Kunden sichtbar/)
    ).toBeInTheDocument()
    expect(screen.queryByText('ticket-list')).not.toBeInTheDocument()
    expect(screen.getByText('customer-list')).toBeInTheDocument()
  })

  it('shows the ticket list to an org admin without explicit grants', async () => {
    render(<CustomerManagementScreen />, {
      wrapper: wrapperFor({ ...baseUser, role: 'admin', permissions: [], pwa_enabled: true }),
    })

    screen.getByRole('tab', { name: 'Lose & QR-Codes' }).click()

    expect(await screen.findByText('ticket-list')).toBeInTheDocument()
  })

  it('replaces the ticket list with a note for a super admin principal, which the endpoints reject', async () => {
    const superAdmin: SuperAdminPrincipal = {
      id: 9,
      username: 'root',
      email: 'root@example.com',
      created_at: '2026-01-01T00:00:00Z',
    }
    render(<CustomerManagementScreen />, { wrapper: wrapperFor(superAdmin) })

    screen.getByRole('tab', { name: 'Lose & QR-Codes' }).click()

    expect(
      await screen.findByText(/nur mit Schreibrecht auf Kunden sichtbar/)
    ).toBeInTheDocument()
    expect(screen.queryByText('ticket-list')).not.toBeInTheDocument()
  })
})
