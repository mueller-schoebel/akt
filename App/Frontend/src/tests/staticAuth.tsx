/**
 * Static auth context for screen tests (AT-353).
 *
 * Screens now hide write actions unless `usePermission(feature, 'write')`
 * holds, so a test needs a known principal. `StaticAuthProvider` supplies one
 * without the boot-time refresh/profile round trip of the real AuthProvider.
 * Defaults to an org admin, which keeps every action visible.
 */

import type { ReactNode } from 'react'
import { AuthContext } from '@shared/context/AuthContext'
import type { User } from '@shared/types/auth'
import { adminTestUser, staticAuthValue } from './staticAuthUsers'

/**
 * Provides a fixed AuthContext to the children.
 * @param props - Provider props.
 * @param props.user - The logged-in user; defaults to `adminTestUser`.
 * @param props.children - The tree under test.
 * @returns The children inside the static AuthContext.
 */
export function StaticAuthProvider({
  user = adminTestUser,
  children,
}: {
  user?: User | null
  children: ReactNode
}) {
  return <AuthContext.Provider value={staticAuthValue(user)}>{children}</AuthContext.Provider>
}
