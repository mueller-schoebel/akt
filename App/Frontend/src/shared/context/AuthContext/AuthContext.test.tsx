/**
 * AuthContext Provider Tests
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, act, waitFor } from '@testing-library/react'
import { useContext } from 'react'
import { message } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { AuthProvider } from './AuthContext'
import { AuthContext } from './authContext'
import { seedRefreshSession } from '@/tests/sessionHelpers'
import { getAccessToken } from '@shared/services/auth/tokenStoreService'
import { getRefreshCsrfToken } from '@shared/services/auth/csrfTokenService'
import type { AuthContextType } from '@shared/types/auth'

let capturedContext: AuthContextType | null = null

const savedUser = {
  id: 1,
  username: 'saved_user',
  email: 'saved@test.example.com',
  role: 'user',
  is_active: true,
  organization_id: 'org-1',
  permissions: [],
}

// Test Consumer component
function TestConsumer() {
  const context = useContext(AuthContext)
  if (context) {
    capturedContext = context
  }
  if (!context) return <div>No Context</div>
  return (
    <div>
      <span data-testid="user">{context.user ? context.user.username : 'Guest'}</span>
      <span data-testid="authenticated">{context.isAuthenticated ? 'Yes' : 'No'}</span>
      <span data-testid="loading">{context.isLoading ? 'Yes' : 'No'}</span>
    </div>
  )
}

describe('AuthContext', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.spyOn(console, 'error').mockImplementation(() => {})
    capturedContext = null
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('starts as Guest and does not call refresh when there is no session cookie', async () => {
    let refreshCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return HttpResponse.json({ access_token: 'x' })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await waitFor(() => expect(screen.getByTestId('loading').textContent).toBe('No'))
    expect(screen.getByTestId('user').textContent).toBe('Guest')
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
    expect(refreshCalls).toBe(0)
  })

  it('silently restores the session on mount via the refresh cookie and loads the profile', async () => {
    seedRefreshSession()
    let profileAuth: string | null = null
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'restored-token' })),
      http.get('*/api/auth/profile', ({ request }) => {
        profileAuth = request.headers.get('Authorization')
        return HttpResponse.json({
          user: { ...savedUser, permissions: ['items:read', 'draws:write'] },
        })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('user').textContent).toBe('saved_user')
      expect(screen.getByTestId('authenticated').textContent).toBe('Yes')
    })
    expect(profileAuth).toBe('Bearer restored-token')
    expect(getAccessToken()).toBe('restored-token')
  })

  it('starts logged out when the refresh cookie is rejected', async () => {
    seedRefreshSession()
    server.use(
      http.post('*/api/auth/refresh', () => {
        // A dead session: the server deletes the cookies in the 401 response.
        document.cookie = 'csrf_refresh_token=; path=/; max-age=0'
        return HttpResponse.json(
          { error: 'revoked', error_code: 'auth.token_revoked' },
          { status: 401 }
        )
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await waitFor(() => expect(screen.getByTestId('loading').textContent).toBe('No'))
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
    expect(getAccessToken()).toBeNull()
  })

  it('starts logged out, without a logout request, when the restore refresh is not settled (#862)', async () => {
    // Decision: the wait inside the refresh already gave another tab's rotation its chance, and the
    // rejected cookie must not be re-sent, so start logged out locally. No logout POST: it would revoke
    // a family that is still alive server-side. A later reload or login starts over.
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    document.cookie = 'csrf_refresh_token=restore-unsettled; path=/'
    let logoutCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () =>
        HttpResponse.json({ error: 'revoked', error_code: 'auth.token_revoked' }, { status: 401 })
      ),
      http.post('*/api/auth/logout', () => {
        logoutCalls += 1
        return HttpResponse.json({ message: 'ok' })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    for (let step = 0; step < 60; step += 1) {
      await act(async () => {
        await vi.advanceTimersByTimeAsync(50)
      })
    }
    vi.useRealTimers()
    await waitFor(() => expect(screen.getByTestId('loading').textContent).toBe('No'))
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
    expect(getAccessToken()).toBeNull()
    expect(logoutCalls).toBe(0)
  })

  it('starts logged out without a logout request when the restore is rate-limited', async () => {
    seedRefreshSession()
    let logoutCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () =>
        HttpResponse.json(
          { error: 'Too many attempts', error_code: 'auth.rate_limited' },
          { status: 429 }
        )
      ),
      http.post('*/api/auth/logout', () => {
        logoutCalls += 1
        return HttpResponse.json({ message: 'ok' })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await waitFor(() => expect(screen.getByTestId('loading').textContent).toBe('No'))
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
    expect(logoutCalls).toBe(0)
    // The cookie stays, so the next reload can restore the session.
    expect(document.cookie).toContain('csrf_refresh_token=')
  })

  it('never writes tokens or the profile to localStorage', async () => {
    seedRefreshSession()
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'restored-token' })),
      http.get('*/api/auth/profile', () => HttpResponse.json({ user: savedUser })),
      http.post('*/api/auth/login', () =>
        HttpResponse.json({ access_token: 'login-token', user: savedUser })
      )
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    await waitFor(() => expect(screen.getByTestId('user').textContent).toBe('saved_user'))
    await act(async () => {
      await capturedContext?.login({ username: 'x', password: 'y' })
    })

    expect(localStorage.length).toBe(0)
  })

  it('removes tokens and the cached profile left in localStorage by older releases', async () => {
    localStorage.setItem('access_token', 'legacy')
    localStorage.setItem('refresh_token', 'legacy')
    localStorage.setItem('user', JSON.stringify(savedUser))

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await waitFor(() => expect(screen.getByTestId('loading').textContent).toBe('No'))
    expect(localStorage.getItem('access_token')).toBeNull()
    expect(localStorage.getItem('refresh_token')).toBeNull()
    expect(localStorage.getItem('user')).toBeNull()
    // The legacy session is not trusted: the user logs in once more.
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
  })

  it('does not resurrect the session if logout completes before the profile load resolves', async () => {
    seedRefreshSession()
    let resolveProfile: (value: unknown) => void = () => {}
    const profileResponse = new Promise((resolve) => {
      resolveProfile = resolve
    })
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'restored-token' })),
      http.get('*/api/auth/profile', async () => {
        await profileResponse
        return HttpResponse.json({ user: savedUser })
      }),
      http.post('*/api/auth/logout', () => HttpResponse.json({}))
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await waitFor(() => expect(getAccessToken()).toBe('restored-token'))

    await act(async () => {
      await capturedContext?.logout()
    })
    expect(screen.getByTestId('user').textContent).toBe('Guest')

    await act(async () => {
      resolveProfile(undefined)
      await new Promise((resolve) => setTimeout(resolve, 0))
    })

    expect(screen.getByTestId('user').textContent).toBe('Guest')
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
  })

  it('should login successfully and keep the access token in memory only', async () => {
    const mockUser = {
      id: 2,
      username: 'logged_user',
      email: 'logged@test.example.com',
      role: 'user',
      is_active: true,
    }

    server.use(
      http.post('*/api/auth/login', () => {
        return HttpResponse.json({
          access_token: 'access_val',
          user: mockUser,
        })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await act(async () => {
      await capturedContext.login({ username: 'test', password: 'password' })
    })

    expect(screen.getByTestId('user').textContent).toBe('logged_user')
    expect(screen.getByTestId('authenticated').textContent).toBe('Yes')
    expect(getAccessToken()).toBe('access_val')
    expect(localStorage.length).toBe(0)
  })

  it('should handle failed login', async () => {
    server.use(
      http.post('*/api/auth/login', () => {
        return new HttpResponse(JSON.stringify({ error: 'Invalid credentials' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    // Verify rejection is thrown and caught correctly
    await expect(capturedContext.login({ username: 'test', password: 'password' })).rejects.toThrow(
      'Invalid credentials'
    )

    expect(screen.getByTestId('user').textContent).toBe('Guest')
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
  })

  it('should logout, send the CSRF header and clear the in-memory session', async () => {
    const mockUser = {
      id: 1,
      username: 'logout_user',
      email: 'logout@test.example.com',
      role: 'user',
      is_active: true,
    }
    seedRefreshSession()
    let logoutCsrf: string | null = null

    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'token_123' })),
      http.get('*/api/auth/profile', () => HttpResponse.json({ user: mockUser })),
      http.post('*/api/auth/logout', ({ request }) => {
        logoutCsrf = request.headers.get('X-CSRF-TOKEN')
        return HttpResponse.json({})
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    // Wait for mount load
    await waitFor(() => {
      expect(screen.getByTestId('user').textContent).toBe('logout_user')
    })

    await act(async () => {
      await capturedContext.logout()
    })

    expect(screen.getByTestId('user').textContent).toBe('Guest')
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
    expect(getAccessToken()).toBeNull()
    expect(logoutCsrf).toBe('test-csrf')
  })

  it('still clears the UI session and warns the user when the logout request fails', async () => {
    seedRefreshSession()
    const messageWarning = vi.spyOn(message, 'warning').mockImplementation(() => undefined as never)
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'token_123' })),
      http.get('*/api/auth/profile', () =>
        HttpResponse.json({
          user: {
            id: 1,
            username: 'logout_user',
            email: 'l@test.example.com',
            role: 'user',
            is_active: true,
          },
        })
      ),
      http.post('*/api/auth/logout', () => HttpResponse.json({ error: 'boom' }, { status: 500 }))
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    await waitFor(() => {
      expect(screen.getByTestId('user').textContent).toBe('logout_user')
    })

    await act(async () => {
      await capturedContext?.logout()
    })

    expect(screen.getByTestId('user').textContent).toBe('Guest')
    expect(getAccessToken()).toBeNull()
    expect(messageWarning).toHaveBeenCalledTimes(1)
    const shown = String(messageWarning.mock.calls[0][0])
    expect(shown).not.toContain('boom')
    expect(shown.length).toBeGreaterThan(0)
  })

  it('shows the translated error_code message when the server rejects the logout (CSRF)', async () => {
    seedRefreshSession()
    const messageWarning = vi.spyOn(message, 'warning').mockImplementation(() => undefined as never)
    server.use(
      http.post('*/api/auth/logout', () =>
        HttpResponse.json(
          { error: 'CSRF token missing or invalid', error_code: 'auth.csrf_invalid' },
          { status: 401 }
        )
      )
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    await waitFor(() => {
      expect(screen.getByTestId('loading').textContent).toBe('No')
    })

    await act(async () => {
      await capturedContext?.logout()
    })

    expect(String(messageWarning.mock.calls[0][0])).toContain('Sitzungsprüfung ist fehlgeschlagen')
  })

  it('should register successfully and login automatically', async () => {
    const mockUser = {
      id: 3,
      username: 'reg',
      email: 'reg@test.example.com',
      role: 'user',
      is_active: true,
    }

    server.use(
      http.post('*/api/auth/register', () => {
        return HttpResponse.json({ message: 'User registered' })
      }),
      http.post('*/api/auth/login', () => {
        return HttpResponse.json({
          access_token: 'reg_access',
          user: mockUser,
        })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await act(async () => {
      await capturedContext.register({
        username: 'reg',
        email: 'reg@test.example.com',
        password: 'password',
      })
    })

    expect(screen.getByTestId('user').textContent).toBe('reg')
    expect(screen.getByTestId('authenticated').textContent).toBe('Yes')
  })

  it('should start demo successfully and keep the token in memory, plus user and demoExpiresAt', async () => {
    const mockUser = {
      id: 42,
      username: 'demo-admin',
      email: 'demo@example.invalid',
      role: 'admin',
      is_active: true,
    }

    server.use(
      http.post('*/api/demo/start', () => {
        return HttpResponse.json({
          message: 'Demo started',
          access_token: 'demo_access',
          user: mockUser,
          demo_expires_at: '2026-07-27T10:00:00Z',
        })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await act(async () => {
      await capturedContext?.startDemo()
    })

    expect(screen.getByTestId('user').textContent).toBe('demo-admin')
    expect(screen.getByTestId('authenticated').textContent).toBe('Yes')
    expect(getAccessToken()).toBe('demo_access')
    expect(localStorage.length).toBe(0)
    expect(capturedContext?.demoExpiresAt).toBe('2026-07-27T10:00:00Z')
  })

  it('should handle failed demo start without setting demoExpiresAt', async () => {
    server.use(
      http.post('*/api/demo/start', () => {
        return new HttpResponse(
          JSON.stringify({ error: 'Demo feature disabled', error_code: 'demo.feature_disabled' }),
          {
            status: 403,
            headers: { 'Content-Type': 'application/json' },
          }
        )
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await expect(capturedContext?.startDemo()).rejects.toThrow()

    expect(screen.getByTestId('user').textContent).toBe('Guest')
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
    expect(capturedContext?.demoExpiresAt).toBeNull()
  })

  it('should clear demoExpiresAt on logout', async () => {
    const mockUser = {
      id: 42,
      username: 'demo-admin',
      email: 'demo@example.invalid',
      role: 'admin',
      is_active: true,
    }

    server.use(
      http.post('*/api/demo/start', () => {
        return HttpResponse.json({
          message: 'Demo started',
          access_token: 'demo_access',
          user: mockUser,
          demo_expires_at: '2026-07-27T10:00:00Z',
        })
      }),
      http.post('*/api/auth/logout', () => {
        return HttpResponse.json({})
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await act(async () => {
      await capturedContext?.startDemo()
    })
    expect(capturedContext?.demoExpiresAt).toBe('2026-07-27T10:00:00Z')

    await act(async () => {
      await capturedContext?.logout()
    })

    expect(capturedContext?.demoExpiresAt).toBeNull()
  })

  it('refreshProfile re-fetches and applies the latest profile', async () => {
    const cachedUser = {
      id: 1,
      username: 'saved_user',
      email: 'saved@test.example.com',
      role: 'user',
      is_active: true,
      created_at: '2026-01-01T00:00:00Z',
    }
    seedRefreshSession()
    server.use(
      http.post('*/api/auth/refresh', () => HttpResponse.json({ access_token: 'token_123' })),
      http.get('*/api/auth/profile', () => HttpResponse.json({ user: cachedUser }))
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('user').textContent).toBe('saved_user')
    })

    server.use(
      http.get('*/api/auth/profile', () => {
        return HttpResponse.json({
          user: { ...cachedUser, currency: 'USD' },
        })
      })
    )

    await act(async () => {
      await capturedContext?.refreshProfile()
    })

    expect((capturedContext?.user as typeof cachedUser & { currency?: string })?.currency).toBe(
      'USD'
    )
  })

  it('should refresh token successfully using the cookie session', async () => {
    seedRefreshSession()

    server.use(
      http.post('*/api/auth/refresh', () => {
        return HttpResponse.json({ access_token: 'new_access' })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )

    await act(async () => {
      await capturedContext.refreshToken()
    })

    expect(getAccessToken()).toBe('new_access')
  })
  it('refreshToken does not log out when the refresh is not settled, and rethrows (#862)', async () => {
    document.cookie = 'csrf_refresh_token=ctx-unsettled-1; path=/'
    let refreshCalls = 0
    let logoutCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        if (refreshCalls === 1) return HttpResponse.json({ access_token: 'restored' })
        // Another tab rotated meanwhile; the cookie changes once more and the retry loses again.
        document.cookie = `csrf_refresh_token=ctx-unsettled-${refreshCalls}; path=/`
        return HttpResponse.json(
          { error: 'revoked', error_code: 'auth.token_revoked' },
          { status: 401 }
        )
      }),
      http.post('*/api/auth/logout', () => {
        logoutCalls += 1
        return HttpResponse.json({ message: 'ok' })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    await waitFor(() => expect(getAccessToken()).toBe('restored'))

    let thrown: unknown = null
    await act(async () => {
      await capturedContext!.refreshToken().catch((e: unknown) => {
        thrown = e
      })
    })

    expect((thrown as Error | null)?.name).toBe('RefreshNotSettledError')
    expect(logoutCalls).toBe(0)
    expect(getAccessToken()).toBe('restored')
  })

  it('ends the session locally, without a logout request, when an API call finds the refresh dead with the cookie kept (#1039)', async () => {
    // The server keeps the cookies on csrf_invalid; another tab may share this live family, and
    // POST /logout would revoke it for all of them.
    document.cookie = 'csrf_refresh_token=ctx-interceptor-dead-1039; path=/'
    const errorSpy = vi.spyOn(message, 'error').mockImplementation(() => undefined as never)
    let refreshCalls = 0
    let profileCalls = 0
    let logoutCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return refreshCalls === 1
          ? HttpResponse.json({ access_token: 'restored' })
          : HttpResponse.json({ error: 'csrf', error_code: 'auth.csrf_invalid' }, { status: 401 })
      }),
      http.get('*/api/auth/profile', () => {
        profileCalls += 1
        return profileCalls === 1
          ? HttpResponse.json({ user: savedUser })
          : HttpResponse.json({ error: 'expired', error_code: 'auth.token_expired' }, { status: 401 })
      }),
      http.post('*/api/auth/logout', () => {
        logoutCalls += 1
        return HttpResponse.json({ message: 'ok' })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    await waitFor(() => expect(screen.getByTestId('user').textContent).toBe('saved_user'))

    await act(async () => {
      await capturedContext!.refreshProfile()
    })

    await waitFor(() => expect(screen.getByTestId('authenticated').textContent).toBe('No'))
    expect(refreshCalls).toBe(2)
    expect(logoutCalls).toBe(0)
    expect(getAccessToken()).toBeNull()
    expect(getRefreshCsrfToken()).toBe('ctx-interceptor-dead-1039')
    expect(errorSpy).toHaveBeenCalled()
    errorSpy.mockRestore()
  })

  it('refreshToken ends the session locally, without a logout request, when the refresh is dead with the cookie kept (#1039)', async () => {
    document.cookie = 'csrf_refresh_token=ctx-refresh-dead-1039; path=/'
    let refreshCalls = 0
    let logoutCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return refreshCalls === 1
          ? HttpResponse.json({ access_token: 'restored' })
          : HttpResponse.json({ error: 'csrf', error_code: 'auth.csrf_invalid' }, { status: 401 })
      }),
      http.get('*/api/auth/profile', () => HttpResponse.json({ user: savedUser })),
      http.post('*/api/auth/logout', () => {
        logoutCalls += 1
        return HttpResponse.json({ message: 'ok' })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    await waitFor(() => expect(screen.getByTestId('user').textContent).toBe('saved_user'))

    let thrown: unknown = null
    await act(async () => {
      await capturedContext!.refreshToken().catch((e: unknown) => {
        thrown = e
      })
    })

    expect(thrown).not.toBeNull()
    expect(refreshCalls).toBe(2)
    expect(logoutCalls).toBe(0)
    expect(getAccessToken()).toBeNull()
    expect(getRefreshCsrfToken()).toBe('ctx-refresh-dead-1039')
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
  })

  it('refreshToken ends the session locally, without a logout request, when the refresh proves the session dead', async () => {
    document.cookie = 'csrf_refresh_token=ctx-dead; path=/'
    let refreshCalls = 0
    let logoutCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        if (refreshCalls === 1) return HttpResponse.json({ access_token: 'restored' })
        document.cookie = 'csrf_refresh_token=; path=/; max-age=0'
        return HttpResponse.json(
          { error: 'revoked', error_code: 'auth.token_revoked' },
          { status: 401 }
        )
      }),
      http.post('*/api/auth/logout', () => {
        logoutCalls += 1
        return HttpResponse.json({ message: 'ok' })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    await waitFor(() => expect(getAccessToken()).toBe('restored'))

    await act(async () => {
      await capturedContext!.refreshToken().catch(() => undefined)
    })

    // Before #1039 the access token still in memory triggered POST /logout here.
    expect(logoutCalls).toBe(0)
    expect(getAccessToken()).toBeNull()
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
  })
  it('shows the updated user after a password change even if the follow-up refresh fails transiently', async () => {
    document.cookie = 'csrf_refresh_token=ctx-profile; path=/'
    let refreshCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return refreshCalls === 1
          ? HttpResponse.json({ access_token: 'restored' })
          : HttpResponse.json({ error: 'boom' }, { status: 500 })
      }),
      http.get('*/api/auth/profile', () => HttpResponse.json({ user: savedUser })),
      http.put('*/api/auth/profile', () =>
        HttpResponse.json({ user: { ...savedUser, username: 'renamed_user' } })
      )
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    await waitFor(() => expect(screen.getByTestId('user').textContent).toBe('saved_user'))

    await act(async () => {
      await capturedContext!
        .updateProfile({ username: 'renamed_user', password: 'N3w-Passw0rd!' })
        .catch(() => undefined)
    })

    expect(refreshCalls).toBe(2)
    expect(screen.getByTestId('user').textContent).toBe('renamed_user')
  })

  it('ends the session locally, without a logout request, when a rejected cookie never rotates (#862)', async () => {
    document.cookie = 'csrf_refresh_token=ctx-stale; path=/'
    let refreshCalls = 0
    let logoutCalls = 0
    server.use(
      http.post('*/api/auth/refresh', () => {
        refreshCalls += 1
        return refreshCalls === 1
          ? HttpResponse.json({ access_token: 'restored' })
          : HttpResponse.json(
              { error: 'revoked', error_code: 'auth.token_revoked' },
              { status: 401 }
            )
      }),
      http.get('*/api/auth/profile', () => HttpResponse.json({ user: savedUser })),
      http.post('*/api/auth/logout', () => {
        logoutCalls += 1
        return HttpResponse.json({ message: 'ok' })
      })
    )

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>
    )
    await waitFor(() => expect(screen.getByTestId('user').textContent).toBe('saved_user'))

    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    const runRefresh = async () => {
      let thrown: unknown = null
      const pending = capturedContext!.refreshToken().catch((e: unknown) => {
        thrown = e
      })
      for (let step = 0; step < 60; step += 1) {
        await act(async () => {
          await vi.advanceTimersByTimeAsync(50)
        })
      }
      await act(async () => {
        await pending
      })
      return thrown
    }

    expect(((await runRefresh()) as Error).name).toBe('RefreshNotSettledError')
    vi.setSystemTime(Date.now() + 16_000)
    await runRefresh()
    vi.useRealTimers()

    expect(refreshCalls).toBe(2)
    expect(logoutCalls).toBe(0)
    expect(screen.getByTestId('authenticated').textContent).toBe('No')
  })
})
