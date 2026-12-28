/**
 * Test principals and AuthContext values for screen tests (AT-353).
 * Kept apart from `staticAuth.tsx` so that file only exports a component.
 */

import type { AuthContextType, User } from '@shared/types/auth'

/** An org admin: the admin bypass grants every feature at every level. */
export const adminTestUser: User = {
  id: 1,
  username: 'admin',
  email: 'admin@example.com',
  role: 'admin',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'default-test-org-id',
  permissions: [],
  currency: 'EUR',
}

/**
 * Builds a non-admin test user holding exactly the given grant keys.
 * @param permissions - Grant keys such as `items:read`.
 * @returns The user.
 */
export function userWithGrants(permissions: string[]): User {
  return { ...adminTestUser, id: 2, username: 'reader', role: 'user', permissions }
}

/**
 * Builds a static AuthContext value for the given user.
 * @param user - The logged-in principal, or null.
 * @returns The context value; every action is a no-op.
 */
export function staticAuthValue(user: User | null): AuthContextType {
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
    updateProfile: async () => {},
  }
}
