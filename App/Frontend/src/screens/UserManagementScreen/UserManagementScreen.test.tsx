import { describe, it, expect, beforeAll, beforeEach, vi } from 'vitest'
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { useIsMobile } from '@shared/hooks'
import { UserManagementScreen } from './UserManagementScreen'
import { http, HttpResponse, delay } from 'msw'
import { server } from '@/tests/mswServer'

import { App } from 'antd'
import { StaticAuthProvider } from '@/tests/staticAuth'

vi.mock('@shared/hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@shared/hooks')>()
  return { ...actual, useIsMobile: vi.fn() }
})

const mockUseIsMobile = vi.mocked(useIsMobile)

// Wrap component with necessary context providers
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>
        <StaticAuthProvider>{children}</StaticAuthProvider>
      </App>
    </I18nextProvider>
  )
}

describe('UserManagementScreen', () => {
  beforeEach(() => {
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
  })

  beforeAll(() => {
    // Setup global window matchMedia mock (needed for Ant Design components in jsdom)
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    })
  })

  const mockUsersList = {
    users: [
      {
        id: 1,
        username: 'admin',
        email: 'admin@example.com',
        role: 'admin',
        is_active: true,
        created_at: '2026-07-16T12:00:00Z',
      },
      {
        id: 2,
        username: 'regularuser',
        email: 'user@example.com',
        role: 'user',
        is_active: true,
        created_at: '2026-07-16T12:00:00Z',
      },
    ],
    pagination: {
      page: 1,
      per_page: 10,
      total: 2,
      pages: 1,
      has_next: false,
      has_prev: false,
    },
  }

  const setupDefaultHandlers = () => {
    server.use(
      http.get('*/api/auth/profile', () => {
        return HttpResponse.json({
          user: {
            id: 1,
            username: 'admin',
            email: 'admin@example.com',
            role: 'admin',
            is_active: true,
          },
        })
      }),
      http.get('*/api/auth/users', async () => {
        // Long enough for antd's Spin overlay to actually mount its
        // spinning class before the response resolves — 20ms used to work
        // only because an unrelated refetch-loop bug (AT-199) fired this
        // request twice per reload, giving the DOM extra time by accident.
        // Fixing that loop exposed this as a real race (AT-161): a single
        // fast-enough response can resolve before Spin's mount/animation
        // frame ever paints the spinning class, so waitForTableReload's
        // "appears" check polls right through it.
        await delay(100)
        return HttpResponse.json(mockUsersList)
      })
    )
  }

  const waitForTableLoad = async () => {
    // Wait for the table data to be rendered first to avoid initial mount races
    await screen.findByText('regularuser')
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    })
  }

  // Gates the *second* GET /api/auth/users call (the reload after a
  // mutation) on an explicitly-resolved promise instead of a fixed delay:
  // even a generous fixed delay races under CPU-contended full-suite runs
  // (AT-161's actual root cause). Call the returned release function once
  // the "appears" check below has already found the spinner, so that check
  // gets as long as it needs, deterministically.
  const gateSecondReload = () => {
    let getCallCount = 0
    let release: (() => void) | undefined
    server.use(
      http.get('*/api/auth/users', async () => {
        getCallCount += 1
        if (getCallCount === 2) {
          await new Promise<void>((resolve) => {
            release = resolve
          })
        }
        return HttpResponse.json(mockUsersList)
      })
    )
    return () => release?.()
  }

  const waitForReloadAppears = () =>
    waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeNull()
    })

  const waitForReloadSettles = () =>
    waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    })

  it('renders user management screen and table content', async () => {
    setupDefaultHandlers()
    render(<UserManagementScreen />, { wrapper: TestWrapper })
    await waitForTableLoad()

    // Wait for the table and content to be rendered
    await waitFor(() => {
      expect(screen.getByText('Benutzerverwaltung')).toBeInTheDocument()
      expect(screen.getByText('admin')).toBeInTheDocument()
      expect(screen.getByText('regularuser')).toBeInTheDocument()
    })
  })

  it('labels the icon-only row actions and explains them in tooltips (AT-299)', async () => {
    setupDefaultHandlers()
    render(<UserManagementScreen />, { wrapper: TestWrapper })
    await waitForTableLoad()
    await screen.findByText('regularuser')

    expect(screen.getAllByRole('button', { name: /Benutzer bearbeiten/ }).length).toBeGreaterThan(0)
    expect(screen.getAllByRole('button', { name: /Benutzer löschen/ }).length).toBeGreaterThan(0)
    expect(
      screen.getAllByRole('button', { name: /Berechtigungen festlegen/ }).length
    ).toBeGreaterThan(0)
    // Row 0 is the signed-in admin, whose reset button is disabled (no tooltip).
    const reset = screen.getAllByRole('button', { name: /Passwort zurücksetzen/ })[1]
    fireEvent.mouseEnter(reset)
    expect(await screen.findByRole('tooltip')).toHaveTextContent(/neuen Passwort anmelden/)
  })

  // 90s: userEvent.type() across three fields simulates real per-character
  // key events, which v8 coverage instrumentation (on by default as of
  // AT-188) roughly doubles the cost of — measured exceeding the global
  // 60s testTimeout under coverage while passing comfortably (~2.5s)
  // uninstrumented. An explicit per-test override here keeps the global
  // default tight for everything else instead of inflating it for the two
  // atypically typing-heavy tests below.
  it('opens and submits create user modal', async () => {
    setupDefaultHandlers()
    let capturedBody: Record<string, unknown> | null = null
    const releaseReload = gateSecondReload()
    server.use(
      http.post('*/api/auth/users', async ({ request }) => {
        const body = (await request.json()) as Record<string, unknown>
        capturedBody = body
        return HttpResponse.json({
          id: 3,
          username: body.username,
          email: body.email,
          role: body.role,
          is_active: true,
          created_at: '2026-07-16T12:00:00Z',
        })
      })
    )

    render(<UserManagementScreen />, { wrapper: TestWrapper })
    const user = userEvent.setup()
    await waitForTableLoad()

    // Click on "Neuer Benutzer"
    const addBtn = screen.getByRole('button', { name: /Neuer Benutzer/i })
    await user.click(addBtn)

    // Wait for modal to open
    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })

    // Scoped to the dialog: the now-sortable "Benutzername"/"E-Mail-Adresse"
    // column headers also carry an aria-label matching their title (AT-148),
    // so an unscoped getByLabelText would match both the header and the field.
    const dialog = within(screen.getByRole('dialog'))

    // Fill form
    await user.type(dialog.getByLabelText('Benutzername'), 'newuser')
    await user.type(dialog.getByLabelText('E-Mail-Adresse'), 'new@example.com')
    await user.type(dialog.getByLabelText('Passwort'), 'SecurePassword123!')

    // Submit form
    const submitBtn = dialog.getByRole('button', { name: /OK/i })
    await user.click(submitBtn)

    await waitFor(() => {
      expect(capturedBody).toEqual({
        username: 'newuser',
        email: 'new@example.com',
        password: 'SecurePassword123!',
        role: 'user',
      })
    })
    await waitForReloadAppears()
    releaseReload()
    await waitForReloadSettles()
  }, 90000)

  // See the comment above 'opens and submits create user modal' — same
  // userEvent.type() coverage-overhead reasoning (fewer characters here,
  // but still measured exceeding the global timeout under full-suite
  // coverage load).
  it('opens and submits edit user modal', async () => {
    setupDefaultHandlers()
    let capturedBody: Record<string, unknown> | null = null
    const releaseReload = gateSecondReload()
    server.use(
      http.put('*/api/auth/users/2', async ({ request }) => {
        const body = (await request.json()) as Record<string, unknown>
        capturedBody = body
        return HttpResponse.json({
          id: 2,
          username: 'regularuser',
          email: body.email,
          role: body.role,
          is_active: body.is_active,
          created_at: '2026-07-16T12:00:00Z',
        })
      })
    )

    render(<UserManagementScreen />, { wrapper: TestWrapper })
    const user = userEvent.setup()
    await waitForTableLoad()

    // Click "edit" icon for the regularuser (which is the second row)
    const editBtns = screen.getAllByRole('button', { name: /Benutzer bearbeiten/ })
    // The second row edit button (index 1 since index 0 is first row edit)
    fireEvent.click(editBtns[1])

    // Wait for edit modal
    await waitFor(() => {
      expect(screen.getByText('Benutzer bearbeiten: regularuser')).toBeInTheDocument()
    })

    // Scoped to the dialog — see the create-modal test above for why.
    const dialog = within(screen.getByRole('dialog'))

    // Edit email
    const emailInput = dialog.getByLabelText('E-Mail-Adresse')
    await user.clear(emailInput)
    await user.type(emailInput, 'updateduser@example.com')

    // Submit
    const submitBtn = dialog.getByRole('button', { name: /OK/i })
    await user.click(submitBtn)

    await waitFor(() => {
      expect(capturedBody).toEqual({
        email: 'updateduser@example.com',
        role: 'user',
        is_active: true,
      })
    })
    await waitForReloadAppears()
    releaseReload()
    await waitForReloadSettles()
  }, 90000)

  it('opens and submits reset password modal', async () => {
    setupDefaultHandlers()
    let capturedBody: Record<string, unknown> | null = null
    server.use(
      http.post('*/api/auth/users/2/reset-password', async ({ request }) => {
        capturedBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({ message: 'Password reset successfully' })
      })
    )

    render(<UserManagementScreen />, { wrapper: TestWrapper })
    const user = userEvent.setup()
    await waitForTableLoad()

    // Click "key" icon for regularuser (index 1)
    const resetBtns = screen.getAllByRole('button', { name: /Passwort zurücksetzen/ })
    fireEvent.click(resetBtns[1])

    // Wait for reset modal
    await waitFor(() => {
      expect(screen.getByText('Passwort zurücksetzen: regularuser')).toBeInTheDocument()
    })

    // Fill new password
    await user.type(screen.getByLabelText('Neues Passwort'), 'NewPassword123!')
    await user.type(screen.getByLabelText('Ihr aktuelles Passwort'), 'AdminPass123!')

    // Submit
    const submitBtn = screen.getByRole('button', { name: /OK/i })
    await user.click(submitBtn)

    await waitFor(() => {
      expect(capturedBody).toEqual({
        password: 'NewPassword123!',
        current_password: 'AdminPass123!',
      })
    })

    // Wait for modal to fully close and settle to avoid act() warnings
    await waitFor(() => {
      expect(screen.queryByText('Passwort zurücksetzen: regularuser')).toBeNull()
    })
  })

  it('opens and submits manage permissions modal', async () => {
    setupDefaultHandlers()
    let capturedBody: Record<string, unknown> | null = null
    server.use(
      http.put('*/api/auth/users/2/permissions', async ({ request }) => {
        capturedBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json({
          message: 'Permissions updated successfully',
          permissions: ['items:read', 'items:write'],
        })
      })
    )

    render(<UserManagementScreen />, { wrapper: TestWrapper })
    const user = userEvent.setup()
    await waitForTableLoad()

    // Only regularuser (non-admin) has the permissions action.
    const permissionBtns = screen.getAllByRole('button', { name: /Berechtigungen festlegen/ })
    expect(permissionBtns).toHaveLength(1)
    fireEvent.click(permissionBtns[0])

    await waitFor(() => {
      expect(screen.getByText('Berechtigungen verwalten: regularuser')).toBeInTheDocument()
    })

    // AT-353: ticking "Bearbeiten" (write) also ticks "Lesen" (read).
    await user.click(screen.getByLabelText('Preise: Bearbeiten'))

    // A new grant needs the caller's current password (#991).
    fireEvent.change(await screen.findByLabelText('Ihr aktuelles Passwort'), {
      target: { value: 'AdminPass123!' },
    })
    const submitBtn = screen.getByRole('button', { name: /OK/i })
    await user.click(submitBtn)

    await waitFor(() => {
      expect(capturedBody).not.toBeNull()
    })
    const body = capturedBody as { features: string[]; current_password?: string } | null
    expect((body?.features ?? []).sort()).toEqual(['items:read', 'items:write'])
    expect(body?.current_password).toBe('AdminPass123!')

    await waitFor(() => {
      expect(screen.queryByText('Berechtigungen verwalten: regularuser')).toBeNull()
    })
  })

  it('disables own password reset and own email edit (changed in the profile instead)', async () => {
    setupDefaultHandlers()
    render(<UserManagementScreen />, { wrapper: TestWrapper })
    await waitForTableLoad()

    const resetBtns = screen.getAllByRole('button', { name: /Passwort zurücksetzen/ })
    expect(resetBtns[0]).toBeDisabled()
    expect(resetBtns[1]).toBeEnabled()

    fireEvent.click(screen.getAllByRole('button', { name: /Benutzer bearbeiten/ })[0])
    const dialog = within(await screen.findByRole('dialog'))
    expect(dialog.getByLabelText('E-Mail-Adresse')).toBeDisabled()
  })

  describe('re-authentication for admin-privilege actions (#868)', () => {
    const otherAdmin = {
      id: 3,
      username: 'otheradmin',
      email: 'other.admin@example.com',
      role: 'admin',
      is_active: true,
      created_at: '2026-07-16T12:00:00Z',
    }

    const useListWithOtherAdmin = () => {
      server.use(
        http.get('*/api/auth/users', async () => {
          await delay(100)
          return HttpResponse.json({
            ...mockUsersList,
            users: [...mockUsersList.users, otherAdmin],
            pagination: { ...mockUsersList.pagination, total: 3 },
          })
        })
      )
    }

    it('asks for the current password only when creating an admin', async () => {
      setupDefaultHandlers()
      let capturedBody: Record<string, unknown> | null = null
      const releaseReload = gateSecondReload()
      server.use(
        http.post('*/api/auth/users', async ({ request }) => {
          capturedBody = (await request.json()) as Record<string, unknown>
          return HttpResponse.json({ ...otherAdmin, id: 4 })
        })
      )

      render(<UserManagementScreen />, { wrapper: TestWrapper })
      const user = userEvent.setup()
      await waitForTableLoad()
      await user.click(screen.getByRole('button', { name: /Neuer Benutzer/i }))
      const dialog = within(await screen.findByRole('dialog'))

      expect(dialog.queryByLabelText('Ihr aktuelles Passwort')).toBeNull()
      fireEvent.change(dialog.getByLabelText('Benutzername'), { target: { value: 'newadmin' } })
      fireEvent.change(dialog.getByLabelText('E-Mail-Adresse'), {
        target: { value: 'newadmin@example.com' },
      })
      fireEvent.change(dialog.getByLabelText('Passwort'), {
        target: { value: 'SecurePassword123!' },
      })
      fireEvent.mouseDown(dialog.getByRole('combobox'))
      await user.click(await screen.findByTitle('Admin'))

      const currentPassword = await dialog.findByLabelText('Ihr aktuelles Passwort')
      await user.click(dialog.getByRole('button', { name: /OK/i }))
      expect(
        await dialog.findByText('Bitte geben Sie Ihr aktuelles Passwort ein.')
      ).toBeInTheDocument()
      expect(capturedBody).toBeNull()

      fireEvent.change(currentPassword, { target: { value: 'AdminPass123!' } })
      await user.click(dialog.getByRole('button', { name: /OK/i }))

      await waitFor(() => {
        expect(capturedBody).toEqual({
          username: 'newadmin',
          email: 'newadmin@example.com',
          password: 'SecurePassword123!',
          role: 'admin',
          current_password: 'AdminPass123!',
        })
      })
      await waitForReloadAppears()
      releaseReload()
      await waitForReloadSettles()
    }, 90000)

    it('sends the current password when promoting a user to admin', async () => {
      setupDefaultHandlers()
      let capturedBody: Record<string, unknown> | null = null
      const releaseReload = gateSecondReload()
      server.use(
        http.put('*/api/auth/users/2', async ({ request }) => {
          capturedBody = (await request.json()) as Record<string, unknown>
          return HttpResponse.json({ ...mockUsersList.users[1], role: 'admin' })
        })
      )

      render(<UserManagementScreen />, { wrapper: TestWrapper })
      const user = userEvent.setup()
      await waitForTableLoad()
      fireEvent.click(screen.getAllByRole('button', { name: /Benutzer bearbeiten/ })[1])
      const dialog = within(await screen.findByRole('dialog'))

      expect(dialog.queryByLabelText('Ihr aktuelles Passwort')).toBeNull()
      fireEvent.mouseDown(dialog.getByRole('combobox'))
      await user.click(await screen.findByTitle('Admin'))
      fireEvent.change(await dialog.findByLabelText('Ihr aktuelles Passwort'), {
        target: { value: 'AdminPass123!' },
      })
      await user.click(dialog.getByRole('button', { name: /OK/i }))

      await waitFor(() => {
        expect(capturedBody).toEqual({
          email: 'user@example.com',
          role: 'admin',
          is_active: true,
          current_password: 'AdminPass123!',
        })
      })
      await waitForReloadAppears()
      releaseReload()
      await waitForReloadSettles()
    }, 90000)

    it('asks for the current password when changing another admin’s email', async () => {
      setupDefaultHandlers()
      useListWithOtherAdmin()

      render(<UserManagementScreen />, { wrapper: TestWrapper })
      await screen.findByText('otheradmin')
      await waitForTableLoad()
      fireEvent.click(screen.getAllByRole('button', { name: /Benutzer bearbeiten/ })[2])
      const dialog = within(await screen.findByRole('dialog'))

      expect(dialog.queryByLabelText('Ihr aktuelles Passwort')).toBeNull()
      fireEvent.change(dialog.getByLabelText('E-Mail-Adresse'), {
        target: { value: 'takeover@example.com' },
      })
      expect(await dialog.findByLabelText('Ihr aktuelles Passwort')).toBeInTheDocument()
    })

    it('asks for the current password when demoting another admin (#991)', async () => {
      setupDefaultHandlers()
      useListWithOtherAdmin()

      render(<UserManagementScreen />, { wrapper: TestWrapper })
      const user = userEvent.setup()
      await screen.findByText('otheradmin')
      await waitForTableLoad()
      fireEvent.click(screen.getAllByRole('button', { name: /Benutzer bearbeiten/ })[2])
      const dialog = within(await screen.findByRole('dialog'))

      expect(dialog.queryByLabelText('Ihr aktuelles Passwort')).toBeNull()
      fireEvent.mouseDown(dialog.getByRole('combobox'))
      await user.click(await screen.findByTitle('Benutzer'))
      expect(await dialog.findByLabelText('Ihr aktuelles Passwort')).toBeInTheDocument()
    })

    it('deletes another admin only with the current password (#991)', async () => {
      setupDefaultHandlers()
      let capturedBody: unknown = null
      // Like gateSecondReload, but the list includes otheradmin.
      let getCallCount = 0
      let release: (() => void) | undefined
      const releaseReload = () => release?.()
      server.use(
        http.get('*/api/auth/users', async () => {
          getCallCount += 1
          if (getCallCount === 2) {
            await new Promise<void>((resolve) => {
              release = resolve
            })
          }
          return HttpResponse.json({
            ...mockUsersList,
            users: [...mockUsersList.users, otherAdmin],
            pagination: { ...mockUsersList.pagination, total: 3 },
          })
        })
      )
      server.use(
        http.delete('*/api/auth/users/3', async ({ request }) => {
          // Flask reads current_password via get_json(), which needs a JSON content type.
          expect(request.headers.get('content-type')).toContain('application/json')
          capturedBody = await request.json()
          return HttpResponse.json({ message: 'User deleted successfully' })
        })
      )

      render(<UserManagementScreen />, { wrapper: TestWrapper })
      const user = userEvent.setup()
      await screen.findByText('otheradmin')
      await waitForTableLoad()
      fireEvent.click(screen.getAllByRole('button', { name: /Benutzer löschen/ })[2])
      const dialog = within(await screen.findByRole('dialog'))

      await user.click(dialog.getByRole('button', { name: /OK/i }))
      expect(await dialog.findByText('Bitte geben Sie Ihr aktuelles Passwort ein.')).toBeInTheDocument()
      expect(capturedBody).toBeNull()

      fireEvent.change(dialog.getByLabelText('Ihr aktuelles Passwort'), {
        target: { value: 'AdminPass123!' },
      })
      await user.click(dialog.getByRole('button', { name: /OK/i }))

      await waitFor(() => {
        expect(capturedBody).toEqual({ current_password: 'AdminPass123!' })
      })
      await waitForReloadAppears()
      releaseReload()
      await waitForReloadSettles()
    }, 90000)

    it('shows the translated error when removing the last admin (#991)', async () => {
      setupDefaultHandlers()
      useListWithOtherAdmin()
      server.use(
        http.delete('*/api/auth/users/3', () =>
          HttpResponse.json(
            { error: 'last admin', error_code: 'user.last_admin' },
            { status: 400 }
          )
        )
      )

      render(<UserManagementScreen />, { wrapper: TestWrapper })
      const user = userEvent.setup()
      await screen.findByText('otheradmin')
      await waitForTableLoad()
      fireEvent.click(screen.getAllByRole('button', { name: /Benutzer löschen/ })[2])
      const dialog = within(await screen.findByRole('dialog'))
      fireEvent.change(dialog.getByLabelText('Ihr aktuelles Passwort'), {
        target: { value: 'AdminPass123!' },
      })
      await user.click(dialog.getByRole('button', { name: /OK/i }))

      expect(
        await screen.findByText(
          'Der letzte aktive Administrator der Organisation kann nicht herabgestuft, deaktiviert oder gelöscht werden.'
        )
      ).toBeInTheDocument()
    })

    it('shows the translated error when the current password is wrong on an admin reset', async () => {
      setupDefaultHandlers()
      useListWithOtherAdmin()
      let capturedBody: Record<string, unknown> | null = null
      server.use(
        http.post('*/api/auth/users/3/reset-password', async ({ request }) => {
          capturedBody = (await request.json()) as Record<string, unknown>
          return HttpResponse.json(
            { error: 'Current password is incorrect', error_code: 'auth.reauth_invalid' },
            { status: 403 }
          )
        })
      )

      render(<UserManagementScreen />, { wrapper: TestWrapper })
      const user = userEvent.setup()
      await screen.findByText('otheradmin')
      await waitForTableLoad()
      fireEvent.click(screen.getAllByRole('button', { name: /Passwort zurücksetzen/ })[2])
      const dialog = within(await screen.findByRole('dialog'))

      fireEvent.change(dialog.getByLabelText('Neues Passwort'), {
        target: { value: 'NewPassword123!' },
      })
      fireEvent.change(dialog.getByLabelText('Ihr aktuelles Passwort'), {
        target: { value: 'WrongPass123!' },
      })
      await user.click(dialog.getByRole('button', { name: /OK/i }))

      expect(await screen.findByText('Das aktuelle Passwort ist falsch.')).toBeInTheDocument()
      expect(capturedBody).toEqual({ password: 'NewPassword123!', current_password: 'WrongPass123!' })
      // The wrong password is cleared so it is not resubmitted.
      await waitFor(() => {
        expect(dialog.getByLabelText('Ihr aktuelles Passwort')).toHaveValue('')
      })
    })

    it('reveals the password field when the backend answers auth.reauth_required', async () => {
      setupDefaultHandlers()
      server.use(
        http.put('*/api/auth/users/2', () =>
          HttpResponse.json(
            { error: 'This action requires your current password', error_code: 'auth.reauth_required' },
            { status: 400 }
          )
        )
      )

      render(<UserManagementScreen />, { wrapper: TestWrapper })
      const user = userEvent.setup()
      await waitForTableLoad()
      fireEvent.click(screen.getAllByRole('button', { name: /Benutzer bearbeiten/ })[1])
      const dialog = within(await screen.findByRole('dialog'))

      expect(dialog.queryByLabelText('Ihr aktuelles Passwort')).toBeNull()
      fireEvent.change(dialog.getByLabelText('E-Mail-Adresse'), {
        target: { value: 'renamed@example.com' },
      })
      await user.click(dialog.getByRole('button', { name: /OK/i }))

      expect(
        await screen.findByText('Bitte bestätigen Sie diese Aktion mit Ihrem aktuellen Passwort.')
      ).toBeInTheDocument()
      expect(await dialog.findByLabelText('Ihr aktuelles Passwort')).toBeInTheDocument()
    })

    it('shows a translated message when the re-auth budget is exhausted (429)', async () => {
      setupDefaultHandlers()
      useListWithOtherAdmin()
      server.use(
        http.post('*/api/auth/users/3/reset-password', () =>
          HttpResponse.json(
            { error: 'Too many attempts', error_code: 'auth.rate_limited' },
            { status: 429 }
          )
        )
      )

      render(<UserManagementScreen />, { wrapper: TestWrapper })
      const user = userEvent.setup()
      await screen.findByText('otheradmin')
      await waitForTableLoad()
      fireEvent.click(screen.getAllByRole('button', { name: /Passwort zurücksetzen/ })[2])
      const dialog = within(await screen.findByRole('dialog'))

      fireEvent.change(dialog.getByLabelText('Neues Passwort'), {
        target: { value: 'NewPassword123!' },
      })
      fireEvent.change(dialog.getByLabelText('Ihr aktuelles Passwort'), {
        target: { value: 'AdminPass123!' },
      })
      await user.click(dialog.getByRole('button', { name: /OK/i }))

      expect(
        await screen.findByText(
          'Zu viele Versuche. Bitte warten Sie einige Minuten und versuchen Sie es dann erneut.'
        )
      ).toBeInTheDocument()
    })
  })

  it('calls delete user api on delete confirm', async () => {
    setupDefaultHandlers()
    let deleteCalled = false
    const releaseReload = gateSecondReload()
    server.use(
      http.delete('*/api/auth/users/2', () => {
        deleteCalled = true
        return HttpResponse.json({ message: 'User deleted successfully' })
      })
    )

    render(<UserManagementScreen />, { wrapper: TestWrapper })
    const user = userEvent.setup()
    await waitForTableLoad()

    // Click delete button for regularuser (the first admin row delete button is disabled!)
    const deleteBtns = screen.getAllByRole('button', { name: /Benutzer löschen/ })
    fireEvent.click(deleteBtns[1])

    // Wait for popconfirm to render
    await waitFor(() => {
      expect(screen.getByText(/^Benutzer „.+“ löschen\?$/)).toBeInTheDocument()
    })

    // Click "Ja"
    const confirmBtn = screen.getByRole('button', { name: /Ja/i })
    await user.click(confirmBtn)

    await waitFor(() => {
      expect(deleteCalled).toBe(true)
    })
    await waitForReloadAppears()
    releaseReload()
    await waitForReloadSettles()
  })
})
