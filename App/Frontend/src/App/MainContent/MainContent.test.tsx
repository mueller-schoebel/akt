import { describe, it, expect, beforeAll, beforeEach, afterEach, vi } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App as AntApp } from 'antd'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { seedRefreshSession } from '@/tests/sessionHelpers'
import i18n from '@shared/i18n/i18n'
import { AuthProvider, AppProvider, ThemeProvider } from '@shared/context'
import { MainContent } from './MainContent'

/**
 * Test wrapper providing the i18n + auth + app context MainContent (and the
 * Home tab it renders for org-scoped Users, or the SuperAdminScreen's
 * OrganizationList it renders for SuperAdmin principals) needs.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <AntApp>
        <AuthProvider>
          <AppProvider>
            <ThemeProvider>{children}</ThemeProvider>
          </AppProvider>
        </AuthProvider>
      </AntApp>
    </I18nextProvider>
  )
}

// A SuperAdmin's real login response shape (SuperAdmin.to_dict()): no role,
// no is_active, no organization_id.
const superAdminPrincipal = {
  id: 1,
  username: 'root',
  email: 'root@example.com',
  created_at: '2026-01-01T00:00:00Z',
}

// A regular org-scoped User's login response shape.
const orgUser = {
  id: 1,
  username: 'orguser',
  email: 'org@example.com',
  role: 'user',
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  organization_id: 'org-uuid-1',
}

describe('MainContent', () => {
  /**
   * Stubs window.matchMedia so every media query does (desktop) or does not (mobile) match.
   * @param matches - Whether all media queries should match.
   */
  const stubMatchMedia = (matches: boolean) => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query) => ({
        matches,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    })
  }

  beforeAll(async () => {
    // Ant Design components probe matchMedia in jsdom; not implemented by default.
    stubMatchMedia(false)
    // AT-330: MainContent renders AuthenticatedShell and SuperAdminScreen via
    // React.lazy. On a cold module cache, transforming those dynamic-import
    // graphs alone took >1s, so whichever test first hit a lazy boundary
    // timed out in `waitFor` (default 1000ms) with the Suspense spinner still
    // mounted. Warming the module graph here takes that one-off cost out of
    // every test's assertion window instead of stretching timeouts.
    await Promise.all([import('../AuthenticatedShell'), import('@screens/SuperAdminScreen')])
  })

  beforeEach(() => {
    localStorage.clear()
    // The org-scoped layout mounts YearProvider, which fetches the current
    // year on mount; stub it so that branch doesn't hit an unhandled request.
    server.use(
      http.get('*/api/year', () =>
        HttpResponse.json({ current_year: 2026, updated_at: '2026-01-01T00:00:00Z' })
      )
    )
  })

  it('renders the SuperAdminScreen shell for a SuperAdmin principal, not the tab layout', async () => {
    seedRefreshSession()
    server.use(
      http.get('*/api/admin/organizations', () => HttpResponse.json([])),
      http.get('*/api/platform/clamav', () => HttpResponse.json({ state: 'ok', reason: null })),
      // AuthContext's boot-time background refresh (AT-166) calls this on
      // mount; without a matching override it falls through to the global
      // default handler's generic org-shaped user, which would flip this
      // principal away from SuperAdmin mid-test.
      http.get('*/api/auth/profile', () => HttpResponse.json({ user: superAdminPrincipal }))
    )

    render(
      <TestWrapper>
        <MainContent />
      </TestWrapper>
    )

    // Wait for the lazily rendered screen first: the spinner-free check alone
    // can pass in the gap between the auth spinner and the Suspense fallback.
    expect(await screen.findByText('Organisationsverwaltung')).toBeInTheDocument()
    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })
    // Only the shell's own tabs, none of the org-scoped navigation.
    expect(screen.getAllByRole('tab').map((tab) => tab.textContent)).toEqual([
      'Übersicht',
      'Kennzahlen',
    ])
  })

  it('renders the existing tab layout for a regular org User principal', async () => {
    seedRefreshSession()
    // See the SuperAdmin test above for why this override is required.
    server.use(http.get('*/api/auth/profile', () => HttpResponse.json({ user: orgUser })))

    render(
      <TestWrapper>
        <MainContent />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })

    // AT-220: the desktop tab-bar (role="tablist") is hidden via tabBarStyle
    // in this mobile-defaulted test environment, replaced by the hamburger
    // button that opens MobileNavDrawer. The Tabs content itself (the
    // tabpanel) still mounts, confirming this is the org-scoped tab layout
    // rather than the SuperAdmin shell.
    expect(screen.getByRole('tabpanel')).toBeInTheDocument()
    expect(screen.queryByRole('tablist')).not.toBeInTheDocument()
    // The button's accessible name comes from the MenuOutlined icon's own
    // aria-label ("menu"), not the German title text.
    expect(screen.getByRole('button', { name: 'Menü' })).toBeInTheDocument()
    expect(screen.queryByText('Super Admin')).not.toBeInTheDocument()
  })

  it('bundles theme, language and logout into the header hamburger menu (AT-213)', async () => {
    stubMatchMedia(true)
    seedRefreshSession()
    server.use(http.get('*/api/auth/profile', () => HttpResponse.json({ user: orgUser })))

    render(
      <TestWrapper>
        <MainContent />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })

    expect(
      screen.queryByText(/modulare React-Anwendung|modular React application/i)
    ).not.toBeInTheDocument()
    expect(screen.getByText('Müller & Schoebel Digital Partner GbR')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Menü' }))
    expect(await screen.findByText('Sprache')).toBeInTheDocument()
    expect(screen.getByText('Abmelden')).toBeInTheDocument()

    fireEvent.click(await screen.findByText('Dunkles Design aktivieren'))

    fireEvent.click(screen.getByRole('button', { name: 'Menü' }))
    expect(await screen.findByText('Helles Design aktivieren')).toBeInTheDocument()
    stubMatchMedia(false)
  })

  it('offers language and theme in the mobile nav drawer', async () => {
    seedRefreshSession()
    server.use(http.get('*/api/auth/profile', () => HttpResponse.json({ user: orgUser })))

    render(
      <TestWrapper>
        <MainContent />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Menü' }))
    expect(await screen.findByRole('radio', { name: 'English' })).toBeInTheDocument()
    expect(document.querySelector('button[title="Dunkles Design aktivieren"]')).toBeInTheDocument()
  })

  describe('"Mein Profil" entry (#954)', () => {
    const demoOrgUser = { ...orgUser, role: 'demo', is_demo_org: true }

    /**
     * Renders the app for the given principal and opens the header menu (desktop) or drawer (mobile).
     * @param user - The principal the profile endpoint returns.
     * @param desktop - Whether to render the desktop header menu instead of the mobile drawer.
     */
    const openMenuFor = async (user: Record<string, unknown>, desktop: boolean) => {
      stubMatchMedia(desktop)
      seedRefreshSession()
      server.use(
        http.get('*/api/admin/organizations', () => HttpResponse.json([])),
        http.get('*/api/platform/clamav', () => HttpResponse.json({ state: 'ok', reason: null })),
        http.get('*/api/auth/profile', () => HttpResponse.json({ user }))
      )
      render(
        <TestWrapper>
          <MainContent />
        </TestWrapper>
      )
      fireEvent.click(await screen.findByRole('button', { name: 'Menü' }))
      expect(await screen.findByText('Abmelden')).toBeInTheDocument()
    }

    afterEach(() => stubMatchMedia(false))

    it.each([
      ['header menu', true],
      ['mobile drawer', false],
    ])('is offered to an org user in the %s', async (_label, desktop) => {
      await openMenuFor(orgUser, desktop)
      expect(screen.getByText('Mein Profil')).toBeInTheDocument()
    })

    it.each([
      ['header menu', true],
      ['mobile drawer', false],
    ])('is hidden for a demo-org visitor in the %s', async (_label, desktop) => {
      await openMenuFor(demoOrgUser, desktop)
      expect(screen.queryByText('Mein Profil')).not.toBeInTheDocument()
    })

    it('is hidden in the super admin shell', async () => {
      await openMenuFor(superAdminPrincipal, true)
      expect(screen.queryByText('Mein Profil')).not.toBeInTheDocument()
    })
  })

  it('renders the org-scoped app WITHOUT the demo banner for a regular (non-demo) login', async () => {
    seedRefreshSession()
    // See the SuperAdmin test above for why this override is required.
    server.use(http.get('*/api/auth/profile', () => HttpResponse.json({ user: orgUser })))

    render(
      <TestWrapper>
        <MainContent />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })

    // AT-220: role="tablist" is hidden on mobile via tabBarStyle; assert on
    // the still-mounted tabpanel content instead (see comment above).
    expect(screen.getByRole('tabpanel')).toBeInTheDocument()
    expect(screen.queryByRole('tablist')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Menü' })).toBeInTheDocument()
    expect(
      screen.queryByText(/gemeinsam genutzte Demo-Umgebung|shared demo sandbox/i)
    ).not.toBeInTheDocument()
  })

  it('renders the org-scoped app WITH the shared-sandbox demo banner and a countdown after a demo session starts', async () => {
    // Demo login never seeds a session ahead of time - the
    // session only exists after the anonymous "Demo ausprobieren" flow
    // completes, exactly like a real visitor.
    const demoExpiresAt = new Date(Date.now() + 3 * 60 * 60 * 1000 + 24 * 60 * 1000).toISOString()

    server.use(
      http.post('*/api/demo/start', () =>
        HttpResponse.json({
          message: 'Demo started',
          access_token: 'demo_access',
          user: {
            id: 99,
            username: 'demo-admin',
            email: 'demo@example.invalid',
            role: 'admin',
            is_active: true,
            created_at: '2026-01-01T00:00:00Z',
            organization_id: 'demo-org-uuid',
          },
          demo_expires_at: demoExpiresAt,
        })
      )
    )

    render(
      <TestWrapper>
        <MainContent />
      </TestWrapper>
    )

    await waitFor(() => {
      expect(document.querySelector('.ant-spin-spinning')).not.toBeInTheDocument()
    })

    const demoButton = await screen.findByRole('button', { name: /Demo ausprobieren/i })
    fireEvent.click(demoButton)

    // AT-220: role="tablist" is hidden on mobile via tabBarStyle; assert on
    // the still-mounted tabpanel content instead (see comment above).
    await waitFor(() => {
      expect(screen.getByRole('tabpanel')).toBeInTheDocument()
    })

    expect(screen.queryByRole('tablist')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Menü' })).toBeInTheDocument()
    expect(
      screen.getByText(/gemeinsam genutzte Demo-Umgebung|shared demo sandbox/i)
    ).toBeInTheDocument()
    expect(screen.getByText(/3h 24min/)).toBeInTheDocument()
  })
})
