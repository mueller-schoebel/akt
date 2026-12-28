/**
 * Authentication hook module.
 *
 * Provides access to auth context and user authentication state throughout the app.
 */

import { useContext } from 'react'
import { AuthContext } from '@shared/context/AuthContext'
import type { AuthContextType } from '@shared/types/auth'

/**
 * Hook for accessing authentication context.
 *
 * Provides user authentication state and methods for login, register, logout, and token refresh.
 * Must be used within an AuthProvider component. Throws error if used outside provider.
 * @returns {AuthContextType} Auth context with user state and auth methods
 * @throws {Error} If hook is used outside AuthProvider component
 * @example
 * ```typescript
 * function ProtectedComponent() {
 *   const { user, isAuthenticated, login } = useAuth();
 *
 *   if (!isAuthenticated) {
 *     return <div>Please login</div>;
 *   }
 *
 *   return <div>Welcome, {user?.username}!</div>;
 * }
 * ```
 */
export function useAuth(): AuthContextType {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context as AuthContextType
}
