import { describe, it, expect } from 'vitest'
import { renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { AuthContext } from '@shared/context/AuthContext'
import type { AuthContextType, User } from '@shared/types/auth'
import { usePermission, hasFeaturePermission } from './usePermission'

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

function wrapperFor(value: AuthContextType) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
  }
}

const baseUser: User = {
  id: 1,
  username: 'testuser',
  email: 'test@example.com',
  role: 'user',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'org-1',
  permissions: ['items:read'],
}

describe('hasFeaturePermission', () => {
  it('returns true for admins regardless of grants', () => {
    expect(hasFeaturePermission('draws', 'admin', [])).toBe(true)
  })

  it('returns true for a read check when the read grant is present', () => {
    expect(hasFeaturePermission('items', 'user', ['items:read'])).toBe(true)
  })

  it('returns false when the feature is not granted', () => {
    expect(hasFeaturePermission('draws', 'user', ['items:read', 'items:write'])).toBe(false)
  })

  it('denies a write check for a read-only grant', () => {
    expect(hasFeaturePermission('items', 'user', ['items:read'], 'write')).toBe(false)
  })

  it('allows a write check for a write grant', () => {
    expect(hasFeaturePermission('items', 'user', ['items:read', 'items:write'], 'write')).toBe(true)
  })

  it('treats a write grant as also satisfying read', () => {
    expect(hasFeaturePermission('items', 'user', ['items:write'])).toBe(true)
  })

  it('ignores a legacy bare feature key', () => {
    expect(hasFeaturePermission('items', 'user', ['items'])).toBe(false)
  })

  it('returns true for admins at write level regardless of grants', () => {
    expect(hasFeaturePermission('items', 'admin', [], 'write')).toBe(true)
  })

  it('treats a missing permissions list as no grants', () => {
    expect(hasFeaturePermission('items', 'user', undefined)).toBe(false)
  })
})

describe('usePermission', () => {
  it('returns false when logged out', () => {
    const { result } = renderHook(() => usePermission('items'), {
      wrapper: wrapperFor(makeAuthValue(null)),
    })
    expect(result.current).toBe(false)
  })

  it('returns true for a granted feature', () => {
    const { result } = renderHook(() => usePermission('items'), {
      wrapper: wrapperFor(makeAuthValue(baseUser)),
    })
    expect(result.current).toBe(true)
  })

  it('returns false at write level for a read-only grant', () => {
    const { result } = renderHook(() => usePermission('items', 'write'), {
      wrapper: wrapperFor(makeAuthValue(baseUser)),
    })
    expect(result.current).toBe(false)
  })

  it('returns false for a feature not granted', () => {
    const { result } = renderHook(() => usePermission('draws'), {
      wrapper: wrapperFor(makeAuthValue(baseUser)),
    })
    expect(result.current).toBe(false)
  })

  it('returns true for admins regardless of grants', () => {
    const admin: User = { ...baseUser, role: 'admin', permissions: [] }
    const { result } = renderHook(() => usePermission('draws'), {
      wrapper: wrapperFor(makeAuthValue(admin)),
    })
    expect(result.current).toBe(true)
  })

  it('returns false for a SuperAdmin principal', () => {
    const superAdmin = {
      id: 1,
      username: 'root',
      email: 'root@example.com',
      created_at: '2026-01-01T00:00:00Z',
    }
    const { result } = renderHook(() => usePermission('items'), {
      wrapper: wrapperFor(makeAuthValue(superAdmin)),
    })
    expect(result.current).toBe(false)
  })
})
