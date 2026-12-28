import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { AuthContext } from '@shared/context/AuthContext'
import type { AuthContextType, User } from '@shared/types/auth'
import { PermissionGuard } from './PermissionGuard'

function makeAuthValue(user: AuthContextType['user']): AuthContextType {
  return {
    user,
    isAuthenticated: user !== null,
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

function renderWithAuth(ui: ReactNode, value: AuthContextType) {
  return render(<AuthContext.Provider value={value}>{ui}</AuthContext.Provider>)
}

const userWithItems: User = {
  id: 1,
  username: 'testuser',
  email: 'test@example.com',
  role: 'user',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'org-1',
  permissions: ['items:read'],
}

describe('PermissionGuard', () => {
  it('renders children when the feature is granted', () => {
    renderWithAuth(
      <PermissionGuard feature="items">
        <div>secret content</div>
      </PermissionGuard>,
      makeAuthValue(userWithItems)
    )
    expect(screen.getByText('secret content')).toBeInTheDocument()
  })

  it('renders nothing when the feature is not granted', () => {
    renderWithAuth(
      <PermissionGuard feature="draws">
        <div>secret content</div>
      </PermissionGuard>,
      makeAuthValue(userWithItems)
    )
    expect(screen.queryByText('secret content')).not.toBeInTheDocument()
  })

  it('hides write-level content from a read-only user', () => {
    renderWithAuth(
      <PermissionGuard feature="items" level="write">
        <div>edit button</div>
      </PermissionGuard>,
      makeAuthValue(userWithItems)
    )
    expect(screen.queryByText('edit button')).not.toBeInTheDocument()
  })

  it('shows write-level content to a user with the write grant', () => {
    const writer: User = { ...userWithItems, permissions: ['items:read', 'items:write'] }
    renderWithAuth(
      <PermissionGuard feature="items" level="write">
        <div>edit button</div>
      </PermissionGuard>,
      makeAuthValue(writer)
    )
    expect(screen.getByText('edit button')).toBeInTheDocument()
  })

  it('renders children for admins regardless of grants', () => {
    const admin: User = { ...userWithItems, role: 'admin', permissions: [] }
    renderWithAuth(
      <PermissionGuard feature="draws">
        <div>secret content</div>
      </PermissionGuard>,
      makeAuthValue(admin)
    )
    expect(screen.getByText('secret content')).toBeInTheDocument()
  })
})
