/**
 * Types of the auth context and of the own-profile update (#954), split out of
 * `auth.ts` to keep it small; re-exported from there.
 */

import type { LoginCredentials, Principal, RegisterData, User } from './auth'

/**
 * Request payload for `PUT /api/auth/profile`: the signed-in user changes their own
 * email and/or password. `current_password` is always required (re-authentication).
 */
export interface ProfileUpdateData {
  current_password: string
  email?: string
  password?: string
}

/**
 * Response of `PUT /api/auth/profile`. `access_token` is only present after a password
 * change: the server revoked every earlier token of the user and re-issued an access
 * token (body) plus a refresh cookie (Set-Cookie) for this session.
 */
export interface ProfileUpdateResponse {
  message: string
  user: User
  access_token?: string
}

/**
 * Auth context type for managing authentication state globally.
 *
 * Provides authentication state and methods to login, register, logout, and refresh tokens.
 * Used by AuthContext provider to expose auth functionality throughout the app.
 */
export interface AuthContextType {
  user: Principal | null
  isAuthenticated: boolean
  /** Whether the current `user` is a `SuperAdminPrincipal`; see {@link isSuperAdmin}. */
  isSuperAdmin: boolean
  isLoading: boolean
  /**
   * ISO timestamp the current demo org expires at, or `null` when the
   * session wasn't started via {@link startDemo} (a regular login/register
   * never sets this). Not persisted anywhere — losing it on a page
   * refresh is acceptable, it only feeds a nice-to-have countdown banner,
   * never a security control.
   */
  demoExpiresAt: string | null
  login: (credentials: LoginCredentials) => Promise<void>
  register: (data: RegisterData) => Promise<void>
  logout: () => Promise<void>
  refreshToken: () => Promise<void>
  /** Start (or join) the shared demo organization and log in as its seeded admin user, exactly like a normal login but requiring no credentials. */
  startDemo: () => Promise<void>
  /** Re-fetch the profile from the server and apply it to context, e.g. after AT-200's currency setting changes, without a full re-login. */
  refreshProfile: () => Promise<void>
  /**
   * Change the signed-in user's own email and/or password (`PUT /api/auth/profile`). After a
   * password change the session continues with the re-issued tokens instead of logging out.
   */
  updateProfile: (data: ProfileUpdateData) => Promise<void>
}
