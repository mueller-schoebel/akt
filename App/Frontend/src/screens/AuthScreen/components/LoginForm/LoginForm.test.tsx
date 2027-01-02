import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { http, HttpResponse, delay } from 'msw'
import { server } from '@/tests/mswServer'
import i18n from '@shared/i18n/i18n'
import { LoginForm } from './LoginForm'
import { AuthProvider } from '@shared/context'
import { ThemeProvider } from '@shared/context/ThemeContext'

/**
 * Test wrapper component that provides all necessary context.
 * @param root0 - The component props.
 * @param root0.children - Children nodes.
 * @returns The wrapped children with context providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <ThemeProvider>
        <AuthProvider>{children}</AuthProvider>
      </ThemeProvider>
    </I18nextProvider>
  )
}

describe('LoginForm Component', () => {
  const mockOnSwitchToRegister = vi.fn()

  beforeEach(() => {
    vi.clearAllMocks()
    // Mock localStorage
    const localStorageMock = {
      getItem: vi.fn(),
      setItem: vi.fn(),
      removeItem: vi.fn(),
      clear: vi.fn(),
      length: 0,
      key: vi.fn(),
    }
    global.localStorage = localStorageMock as Storage
  })

  /**
   * Renders the LoginForm component with all necessary providers
   * Uses real i18n integration for testing as close to reality as possible
   * @returns Rendered component with testing utilities
   */
  const renderLoginForm = () => {
    return render(
      <TestWrapper>
        <LoginForm onSwitchToRegister={mockOnSwitchToRegister} />
      </TestWrapper>
    )
  }

  it('renders login form', () => {
    renderLoginForm()

    expect(screen.getByLabelText('Benutzername oder E-Mail')).toBeInTheDocument()
    expect(screen.getByLabelText('Organisation')).toBeInTheDocument()
    // The org field must not hint that a Super Admin login path exists —
    // regular users should have no reason to know about it.
    expect(screen.queryByText('Leer lassen für Super-Admin-Login')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Passwort')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Anmelden/i })).toBeInTheDocument()
  })

  it('shows validation errors for empty fields', async () => {
    const user = userEvent.setup()
    renderLoginForm()

    const submitButton = screen.getByRole('button', { name: /Anmelden/i })
    await user.click(submitButton)

    await waitFor(() => {
      expect(screen.getByText('Bitte geben Sie Ihren Benutzernamen ein')).toBeInTheDocument()
      expect(screen.getByText('Bitte geben Sie Ihr Passwort ein')).toBeInTheDocument()
    })
  })

  it('submits form with valid credentials', async () => {
    const user = userEvent.setup()
    const mockResponse = {
      access_token: 'mock-access-token',
      user: {
        id: 1,
        username: 'testuser',
        email: 'test@example.com',
        role: 'user',
      },
    }

    let capturedUrl = ''
    let capturedBody: unknown = null
    server.use(
      http.post('*/api/auth/login', async ({ request }) => {
        capturedUrl = request.url
        capturedBody = await request.json()
        return HttpResponse.json(mockResponse)
      })
    )

    renderLoginForm()

    const usernameInput = screen.getByLabelText('Benutzername oder E-Mail')
    const passwordInput = screen.getByLabelText('Passwort')
    const submitButton = screen.getByRole('button', { name: /Anmelden/i })

    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'TestPass123!')
    await user.click(submitButton)

    await waitFor(() => {
      expect(capturedUrl).toContain('/api/auth/login')
      expect(capturedBody).toEqual({
        username: 'testuser',
        password: 'TestPass123!',
      })
    })
  })

  it('submits the form without org_slug when the organization field is left blank (optional field)', async () => {
    const user = userEvent.setup()
    const mockResponse = {
      access_token: 'mock-access-token',
      user: {
        id: 1,
        username: 'testuser',
        email: 'test@example.com',
        role: 'user',
      },
    }

    let capturedBody: unknown = null
    server.use(
      http.post('*/api/auth/login', async ({ request }) => {
        capturedBody = await request.json()
        return HttpResponse.json(mockResponse)
      })
    )

    renderLoginForm()

    const usernameInput = screen.getByLabelText('Benutzername oder E-Mail')
    const passwordInput = screen.getByLabelText('Passwort')
    const submitButton = screen.getByRole('button', { name: /Anmelden/i })

    // Deliberately leave the "Organisation" field untouched - it must not block submission.
    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'TestPass123!')
    await user.click(submitButton)

    await waitFor(() => {
      expect(capturedBody).toEqual({
        username: 'testuser',
        password: 'TestPass123!',
      })
    })
  })

  it('includes org_slug in the submitted payload when the organization field is filled in', async () => {
    const user = userEvent.setup()
    const mockResponse = {
      access_token: 'mock-access-token',
      user: {
        id: 1,
        username: 'testuser',
        email: 'test@example.com',
        role: 'user',
      },
    }

    let capturedBody: unknown = null
    server.use(
      http.post('*/api/auth/login', async ({ request }) => {
        capturedBody = await request.json()
        return HttpResponse.json(mockResponse)
      })
    )

    renderLoginForm()

    const usernameInput = screen.getByLabelText('Benutzername oder E-Mail')
    const orgSlugInput = screen.getByLabelText('Organisation')
    const passwordInput = screen.getByLabelText('Passwort')
    const submitButton = screen.getByRole('button', { name: /Anmelden/i })

    await user.type(usernameInput, 'testuser')
    await user.type(orgSlugInput, 'mein-verein-ev')
    await user.type(passwordInput, 'TestPass123!')
    await user.click(submitButton)

    await waitFor(() => {
      expect(capturedBody).toEqual({
        username: 'testuser',
        password: 'TestPass123!',
        org_slug: 'mein-verein-ev',
      })
    })
  })

  it('displays a translated error message on login failure', async () => {
    const user = userEvent.setup()

    server.use(
      http.post('*/api/auth/login', () => {
        return new HttpResponse(
          JSON.stringify({
            error: 'Invalid username or password',
            error_code: 'auth.invalid_credentials',
          }),
          {
            status: 401,
            headers: { 'Content-Type': 'application/json' },
          }
        )
      })
    )

    renderLoginForm()

    const usernameInput = screen.getByLabelText('Benutzername oder E-Mail')
    const passwordInput = screen.getByLabelText('Passwort')
    const submitButton = screen.getByRole('button', { name: /Anmelden/i })

    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'WrongPass!')
    await user.click(submitButton)

    // The raw backend message must never leak through untranslated - the UI shows the
    // translated message resolved from the error_code instead.
    await waitFor(() => {
      expect(screen.getByText('Ungültiger Benutzername oder Passwort.')).toBeInTheDocument()
    })
    expect(screen.queryByText('Invalid username or password')).not.toBeInTheDocument()
  })

  it('falls back to a translated generic message when the backend sends no error_code', async () => {
    const user = userEvent.setup()

    server.use(
      http.post('*/api/auth/login', () => {
        return new HttpResponse(JSON.stringify({ error: 'Some unmapped legacy message' }), {
          status: 401,
          headers: { 'Content-Type': 'application/json' },
        })
      })
    )

    renderLoginForm()

    const usernameInput = screen.getByLabelText('Benutzername oder E-Mail')
    const passwordInput = screen.getByLabelText('Passwort')
    const submitButton = screen.getByRole('button', { name: /Anmelden/i })

    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'WrongPass!')
    await user.click(submitButton)

    await waitFor(() => {
      expect(screen.getByText('Nicht autorisiert')).toBeInTheDocument()
    })
    expect(screen.queryByText('Some unmapped legacy message')).not.toBeInTheDocument()
  })

  it('shows loading state during submission', async () => {
    const user = userEvent.setup()

    server.use(
      http.post('*/api/auth/login', async () => {
        await delay(500)
        return HttpResponse.json({
          access_token: 'token',
          user: { id: 1, username: 'test', email: 'test@test.example.com', role: 'user' },
        })
      })
    )

    renderLoginForm()

    const usernameInput = screen.getByLabelText('Benutzername oder E-Mail')
    const passwordInput = screen.getByLabelText('Passwort')
    const submitButton = screen.getByRole('button', { name: /Anmelden/i })

    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'TestPass123!')
    await user.click(submitButton)

    // Button should show loading state
    expect(screen.getByRole('button', { name: /Wird angemeldet/i })).toBeInTheDocument()
  })

  it('renders the "try demo" button once the demo-status check resolves', async () => {
    renderLoginForm()

    expect(await screen.findByRole('button', { name: /Demo ausprobieren/i })).toBeInTheDocument()
  })

  it('does not render the "try demo" button when the demo feature is disabled', async () => {
    let statusChecked = false
    server.use(
      http.get('*/api/demo/status', () => {
        statusChecked = true
        return HttpResponse.json({ enabled: false })
      })
    )

    renderLoginForm()

    // Wait for the real status check to actually complete (not just
    // asserting an absence that was trivially true before the fetch
    // even resolved), then confirm the button still never appears.
    await waitFor(() => {
      expect(statusChecked).toBe(true)
    })
    expect(screen.queryByRole('button', { name: /Demo ausprobieren/i })).not.toBeInTheDocument()
  })

  it('starts the demo session when the demo button is clicked', async () => {
    const user = userEvent.setup()
    const mockResponse = {
      message: 'Demo started',
      access_token: 'demo-access-token',
      user: {
        id: 99,
        username: 'demo-admin',
        email: 'demo@example.invalid',
        role: 'admin',
      },
      demo_expires_at: '2026-07-27T10:00:00Z',
    }

    let capturedUrl = ''
    let capturedMethod = ''
    server.use(
      http.post('*/api/demo/start', ({ request }) => {
        capturedUrl = request.url
        capturedMethod = request.method
        return HttpResponse.json(mockResponse)
      })
    )

    renderLoginForm()

    const demoButton = await screen.findByRole('button', { name: /Demo ausprobieren/i })
    await user.click(demoButton)

    await waitFor(() => {
      expect(capturedUrl).toContain('/api/demo/start')
      expect(capturedMethod).toBe('POST')
    })
  })

  it('shows a translated error when the demo feature is disabled', async () => {
    const user = userEvent.setup()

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

    renderLoginForm()

    const demoButton = await screen.findByRole('button', { name: /Demo ausprobieren/i })
    await user.click(demoButton)

    await waitFor(() => {
      expect(screen.getByText('Die Demo-Funktion ist derzeit deaktiviert.')).toBeInTheDocument()
    })
  })

  it('calls onSwitchToRegister when register link is clicked', async () => {
    const user = userEvent.setup()
    renderLoginForm()

    const registerLink = screen.getByText('Jetzt registrieren')
    await user.click(registerLink)

    expect(mockOnSwitchToRegister).toHaveBeenCalledTimes(1)
  })

  it('disables form inputs during submission', async () => {
    const user = userEvent.setup()

    server.use(
      http.post('*/api/auth/login', async () => {
        await delay(500)
        return HttpResponse.json({
          access_token: 'token',
          user: { id: 1, username: 'test', email: 'test@test.example.com', role: 'user' },
        })
      })
    )

    renderLoginForm()

    const usernameInput = screen.getByLabelText('Benutzername oder E-Mail') as HTMLInputElement
    const passwordInput = screen.getByLabelText('Passwort') as HTMLInputElement
    const submitButton = screen.getByRole('button', { name: /Anmelden/i })

    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'TestPass123!')
    await user.click(submitButton)

    // Inputs should be disabled during submission
    await waitFor(() => {
      expect(usernameInput).toBeDisabled()
      expect(passwordInput).toBeDisabled()
    })
  })

  it('allows closing error alert', async () => {
    const user = userEvent.setup()

    server.use(
      http.post('*/api/auth/login', () => {
        return new HttpResponse(
          JSON.stringify({
            error: 'Invalid username or password',
            error_code: 'auth.invalid_credentials',
          }),
          {
            status: 401,
            headers: { 'Content-Type': 'application/json' },
          }
        )
      })
    )

    renderLoginForm()

    const usernameInput = screen.getByLabelText('Benutzername oder E-Mail')
    const passwordInput = screen.getByLabelText('Passwort')
    const submitButton = screen.getByRole('button', { name: /Anmelden/i })

    await user.type(usernameInput, 'testuser')
    await user.type(passwordInput, 'Wrong!')
    await user.click(submitButton)

    await waitFor(() => {
      expect(screen.getByText('Ungültiger Benutzername oder Passwort.')).toBeInTheDocument()
    })

    // Find and click close button on alert
    const closeButton = screen.getByRole('button', { name: /close/i })
    await user.click(closeButton)

    await waitFor(() => {
      expect(screen.queryByText('Ungültiger Benutzername oder Passwort.')).not.toBeInTheDocument()
    })
  })
})
