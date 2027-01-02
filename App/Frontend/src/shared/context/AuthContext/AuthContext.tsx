import { useState, useEffect, startTransition } from 'react'
import type { ReactNode } from 'react'
import { message } from 'antd'
import i18n from 'i18next'
import type { Principal, AuthContextType, LoginCredentials, ProfileUpdateData, RegisterData } from '@shared/types/auth'
import { isSuperAdmin } from '@shared/types/auth'
import { apiService } from '@shared/services/api/apiService'
import { authService } from '@shared/services/auth/authService'
import { demoService } from '@shared/services/demo/demoService'
import { getRefreshCsrfToken } from '@shared/services/auth/csrfTokenService'
import { isSessionDead } from '@shared/services/api/apiService/tokenRefresh'
import {
  clearAccessToken,
  clearLegacyAuthStorage,
  getAccessToken,
  setAccessToken,
} from '@shared/services/auth/tokenStoreService'
import { translateApiError } from '@shared/utils'
import { AuthContext } from './authContext'

interface AuthProviderProps {
  children: ReactNode
}

/**
 * Authentication Provider Component.
 *
 * Provides authentication context to child components, managing user login state,
 * silent session restore (HttpOnly refresh cookie -> in-memory access token), token
 * refresh, and logout functionality across the application.
 * @param props - Provider props
 * @returns React element providing AuthContext to children
 */
export function AuthProvider(props: AuthProviderProps) {
  const { children } = props
  const [user, setUser] = useState<Principal | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [demoExpiresAt, setDemoExpiresAt] = useState<string | null>(null)

  /**
   * Keep a successful login/demo-start's access token in memory and update context
   * state. Shared by `login` and `startDemo` since both receive the same
   * `{access_token, user}` shape; the refresh token arrives as an HttpOnly cookie the
   * browser stores itself. Nothing is written to `localStorage` (AT-285).
   * @param session - The access token and user.
   * @param session.access_token - JWT access token.
   * @param session.user - The authenticated principal.
   */
  const applySession = function (session: { access_token: string; user: Principal }) {
    setAccessToken(session.access_token)
    setUser(session.user)
  }

  /**
   * Ends the session in this tab only, for a refresh that proved it dead. No `POST /logout`: a dead family's cookies are already gone, and kept ones may belong to a family other tabs still use (#1039).
   * @param showMessage - Tell the user the session expired.
   */
  const endSessionLocally = function (showMessage: boolean) {
    clearAccessToken()
    setUser(null)
    setDemoExpiresAt(null)
    if (showMessage) message.error(i18n.t('auth.session_expired', { ns: 'shared' }))
  }

  /** User-initiated logout: revokes the session family server-side, then clears the local session. */
  const logout = async function () {
    let logoutError: unknown = null
    try {
      // The cookie alone lets the server end the session: call it whenever one might exist (access token or CSRF cookie).
      if (getAccessToken() || getRefreshCsrfToken()) await authService.logout()
    } catch (error) {
      console.error('Logout error:', error)
      logoutError = error
    } finally {
      endSessionLocally(false)
      if (logoutError) {
        // Signed out locally, but unconfirmed by the server: the cookie may restore the session on reload. Tell the user.
        message.warning(translateApiError(logoutError, i18n.t('auth.logout_failed', { ns: 'shared' })))
      }
    }
  }

  useEffect(function () {
    apiService.setUnauthorizedCallback(() => endSessionLocally(true))
  }, [])

  /**
   * Re-fetch the profile from the server and apply it to context, e.g. after a
   * self-service settings change (AT-200's currency) or at app start. The profile is
   * deliberately not cached client-side. A network hiccup here never forces a logout;
   * only a real 401 (handled globally via apiService's unauthorized callback) does.
   */
  const refreshProfile = async function () {
    const token = getAccessToken()
    if (!token) return
    try {
      const freshUser = await authService.getProfile()
      // A logout (or a different login) may have completed while this request was in
      // flight — applying a stale response now would resurrect a cleared session.
      if (getAccessToken() !== token) return
      setUser(freshUser)
    } catch (error) {
      console.error('Error refreshing profile:', error)
    }
  }

  useEffect(function () {
    // Silent session restore: the access token only lives in memory, so after a
    // reload exchange the HttpOnly refresh cookie for a new one, then load the profile.
    const restoreSession = async function () {
      clearLegacyAuthStorage()
      try {
        if (getRefreshCsrfToken()) {
          await authService.refreshToken()
          await refreshProfile()
        }
      } catch (error) {
        // Dead/absent session or a network error: start logged out.
        console.error('Silent session restore failed:', error)
        clearAccessToken()
      } finally {
        startTransition(() => setIsLoading(false)) // login renders in slices, not one long task (#64)
      }
    }

    restoreSession()
  }, [])

  const login = async function (credentials: LoginCredentials) {
    try {
      const data = await authService.login(credentials)
      applySession(data)
    } catch (error) {
      console.error('Login error:', error)
      throw error
    }
  }

  const startDemo = async function () {
    try {
      const data = await demoService.start()
      applySession(data)
      setDemoExpiresAt(data.demo_expires_at)
    } catch (error) {
      console.error('Demo start error:', error)
      throw error
    }
  }

  const register = async function (data: RegisterData) {
    try {
      await authService.register(data)
      await login({ username: data.username, password: data.password })
    } catch (error) {
      console.error('Registration error:', error)
      throw error
    }
  }

  // A password change revoked every earlier token server-side; swap in the re-issued access token (the refresh cookie arrives
  // via Set-Cookie) so this session continues (#954). Without one, renew via the refresh cookie (ends locally if dead).
  const updateProfile = async function (data: ProfileUpdateData) {
    const result = await authService.updateProfile(data)
    setUser(result.user)
    if (result.access_token) {
      setAccessToken(result.access_token)
    } else if (data.password !== undefined) {
      await refreshToken()
    }
  }

  const refreshToken = async function () {
    try {
      await authService.refreshToken()
    } catch (error) {
      console.error('Token refresh error:', error)
      // Transient failures (network/5xx, unsettled refresh race #862) keep the session. A dead one ends
      // locally only: POST /logout would revoke a family other tabs may still use (#1039).
      if (isSessionDead(error)) endSessionLocally(false)
      throw error
    }
  }

  const value: AuthContextType = {
    user,
    isAuthenticated: !!user,
    isSuperAdmin: isSuperAdmin(user),
    isLoading,
    demoExpiresAt,
    login,
    register,
    logout,
    refreshToken,
    startDemo,
    refreshProfile,
    updateProfile,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
