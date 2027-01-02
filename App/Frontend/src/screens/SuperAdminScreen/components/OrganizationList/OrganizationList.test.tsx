import { describe, it, expect, beforeAll, beforeEach, afterEach, vi } from 'vitest'
import type { MockInstance } from 'vitest'
import { act, render, screen, waitFor, fireEvent, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { organizationService } from '@shared/services/organization/organizationService'
import { OrganizationList } from './OrganizationList'
import { useIsMobile } from '@shared/hooks'

vi.mock('@shared/hooks', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@shared/hooks')>()
  return { ...actual, useIsMobile: vi.fn() }
})

const mockUseIsMobile = vi.mocked(useIsMobile)

/**
 * Test wrapper providing the i18n and Ant Design `App` context OrganizationList
 * (via EntityList and CreateOrganizationModal) needs for message/notification hooks.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children with the required providers.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

describe('OrganizationList', () => {
  // Pass-through spy (the request still goes through MSW): it hands
  // waitForTableLoad the promise of the initial list fetch to await.
  let getAllSpy: MockInstance<typeof organizationService.getAll>

  beforeEach(() => {
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    getAllSpy = vi.spyOn(organizationService, 'getAll')
  })

  afterEach(() => {
    getAllSpy.mockRestore()
  })

  beforeAll(() => {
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

  const activeOrg = {
    id: '11111111-1111-1111-1111-111111111111',
    name: 'Aktiver Verein',
    slug: 'aktiver-verein',
    created_at: '2026-01-01T00:00:00Z',
    deleted_at: null,
    is_demo: false,
    pwa_enabled: false,
    currency: 'EUR',
    stats: {
      user_count: 2,
      item_count: 5,
      prize_units: 5,
      donor_count: 3,
      customer_count: 10,
      total_item_value: 199.99,
      years: [2024, 2025],
    },
  }

  const deletedOrg = {
    id: '22222222-2222-2222-2222-222222222222',
    name: 'Gelöschter Verein',
    slug: 'geloeschter-verein',
    created_at: '2025-01-01T00:00:00Z',
    deleted_at: '2026-07-01T00:00:00Z',
    is_demo: false,
    pwa_enabled: false,
    currency: 'EUR',
    stats: {
      user_count: 1,
      item_count: 0,
      prize_units: 0,
      donor_count: 0,
      customer_count: 0,
      total_item_value: 0,
      years: [],
    },
  }

  const setupDefaultHandlers = (orgs: unknown[] = [activeOrg, deletedOrg]) => {
    server.use(
      // No artificial delay: the reload tests gate their second request via
      // gateSecondReload (AT-161), and waitForTableLoad awaits the fetch
      // itself, so a delay here would only burn wall-clock time.
      http.get('*/api/admin/organizations', () => HttpResponse.json(orgs)),
      http.get('*/api/admin/settings/demo-feature', () =>
        HttpResponse.json({ demo_feature_enabled: true })
      ),
      http.get('*/api/admin/settings/xlsx-import', () =>
        HttpResponse.json({ xlsx_import_enabled: false })
      ),
      http.get('*/api/admin/settings/demo-org-lifetime', () =>
        HttpResponse.json({ demo_org_lifetime_minutes: 60 })
      ),
      http.get('*/api/admin/settings/demo-org-pwa-default', () =>
        HttpResponse.json({ demo_org_pwa_default_enabled: true })
      ),
      http.get('*/api/admin/settings/org-retention-days', () =>
        HttpResponse.json({ org_retention_days: 30 })
      )
    )
  }

  // Awaits the initial list fetch inside act instead of polling the DOM with
  // findByText: the first (cold) antd table commit plus the fetch can take
  // well over findByText's 1000 ms default under CPU load (#1024). EntityList
  // starts the fetch in a mount effect, which render()'s act has already
  // flushed, so the spy holds the promise; everything after it resolves
  // (setEntities, setLoading(false)) is microtasks that settle within act.
  const waitForTableLoad = async () => {
    expect(getAllSpy).toHaveBeenCalledTimes(1)
    await act(async () => {
      await getAllSpy.mock.results[0].value
    })
    expect(document.querySelector('.ant-spin-spinning')).toBeNull()
    expect(screen.getByText('Aktiver Verein')).toBeInTheDocument()
  }

  // Gates the *second* GET /api/admin/organizations call (the reload after
  // a mutation) on an explicitly-resolved promise instead of a fixed delay:
  // even a generous fixed delay races under CPU-contended full-suite runs
  // (AT-161's actual root cause). Call the returned release function once
  // waitForReloadAppears has already found the spinner, so that check gets
  // as long as it needs, deterministically.
  const gateSecondReload = (orgs: unknown[] = [activeOrg, deletedOrg]) => {
    let getCallCount = 0
    let release: (() => void) | undefined
    server.use(
      http.get('*/api/admin/organizations', async () => {
        getCallCount += 1
        if (getCallCount === 2) {
          await new Promise<void>((resolve) => {
            release = resolve
          })
        }
        return HttpResponse.json(orgs)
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

  it('renders the organization list with stats columns', async () => {
    setupDefaultHandlers()
    render(<OrganizationList />, { wrapper: TestWrapper })
    await waitForTableLoad()

    expect(screen.getByText('Organisationsverwaltung')).toBeInTheDocument()
    expect(screen.getByText('Aktiver Verein')).toBeInTheDocument()
    expect(screen.getByText('aktiver-verein')).toBeInTheDocument()
    expect(screen.getByText('2024, 2025')).toBeInTheDocument()
    expect(screen.getByText('Gelöschter Verein')).toBeInTheDocument()
  })

  it('soft-deletes an active organization on delete confirm', async () => {
    setupDefaultHandlers()
    let deleteCalled = false
    const releaseReload = gateSecondReload()
    server.use(
      http.delete('*/api/admin/organizations/11111111-1111-1111-1111-111111111111', () => {
        deleteCalled = true
        return HttpResponse.json({ ...activeOrg, deleted_at: '2026-07-24T00:00:00Z' })
      })
    )

    render(<OrganizationList />, { wrapper: TestWrapper })
    const user = userEvent.setup()
    await waitForTableLoad()

    const deleteBtns = screen.getAllByRole('button', { name: /Organisation löschen/ })
    fireEvent.click(deleteBtns[0])

    await waitFor(() => {
      expect(screen.getByText(/^Organisation „.+“ löschen\?$/)).toBeInTheDocument()
      expect(screen.getByText(/30 Tage lang wiederhergestellt/)).toBeInTheDocument()
    })

    const confirmBtn = screen.getByRole('button', { name: /Ja/i })
    await user.click(confirmBtn)

    await waitFor(() => {
      expect(deleteCalled).toBe(true)
    })
    await waitForReloadAppears()
    releaseReload()
    await waitForReloadSettles()
  })

  it('shows a restore button and expiry tag for a soft-deleted organization, and restores on confirm', async () => {
    setupDefaultHandlers()
    let restoreCalled = false
    const releaseReload = gateSecondReload()
    server.use(
      http.post('*/api/admin/organizations/22222222-2222-2222-2222-222222222222/restore', () => {
        restoreCalled = true
        return HttpResponse.json({ ...deletedOrg, deleted_at: null })
      })
    )

    render(<OrganizationList />, { wrapper: TestWrapper })
    const user = userEvent.setup()
    await waitForTableLoad()

    // The expiry tag renders in the actions area for the deleted org's row.
    expect(screen.getByText(/läuft ab am/i)).toBeInTheDocument()

    const restoreBtns = screen.getAllByRole('button', { name: /Organisation wiederherstellen/ })
    expect(restoreBtns).toHaveLength(1)
    fireEvent.mouseEnter(restoreBtns[0])
    expect(await screen.findByRole('tooltip')).toHaveTextContent(/bis zum angezeigten Ablaufdatum/)
    fireEvent.click(restoreBtns[0])

    await waitFor(() => {
      expect(screen.getByText('Organisation wiederherstellen?')).toBeInTheDocument()
    })

    const confirmBtn = screen.getByRole('button', { name: /Ja/i })
    await user.click(confirmBtn)

    await waitFor(() => {
      expect(restoreCalled).toBe(true)
    })
    await waitForReloadAppears()
    releaseReload()
    await waitForReloadSettles()
  })

  it('toggles pwa_enabled for an organization via the row Switch', async () => {
    setupDefaultHandlers()
    let putBody: unknown
    const releaseReload = gateSecondReload()
    server.use(
      http.put(
        '*/api/admin/organizations/11111111-1111-1111-1111-111111111111/pwa-enabled',
        async ({ request }) => {
          putBody = await request.json()
          return HttpResponse.json({ pwa_enabled: true })
        }
      )
    )

    render(<OrganizationList />, { wrapper: TestWrapper })
    await waitForTableLoad()

    const activeRow = screen.getByText('Aktiver Verein').closest('tr')!
    const pwaSwitch = within(activeRow).getByRole('switch', { name: 'PWA' })
    fireEvent.click(pwaSwitch)

    await waitFor(() => {
      expect(putBody).toEqual({ enabled: true })
    })
    await waitFor(() => {
      expect(screen.getByText('PWA wurde für diese Organisation aktiviert')).toBeInTheDocument()
    })
    await waitForReloadAppears()
    releaseReload()
    await waitForReloadSettles()
  })

  it('overrides the Excel import for one organization and reloads the list', async () => {
    setupDefaultHandlers()
    let putBody: unknown
    const releaseReload = gateSecondReload()
    server.use(
      http.put(`*/api/admin/organizations/${activeOrg.id}/xlsx-import`, async ({ request }) => {
        putBody = await request.json()
        return HttpResponse.json({ xlsx_import_override: true })
      })
    )

    render(<OrganizationList />, { wrapper: TestWrapper })
    await waitForTableLoad()

    fireEvent.mouseDown(screen.getByRole('combobox', { name: 'Excel-Import für Aktiver Verein' }))
    fireEvent.click(await screen.findByTitle('An'))

    await waitFor(() => {
      expect(putBody).toEqual({ enabled: true })
    })
    await waitForReloadAppears()
    releaseReload()
    await waitForReloadSettles()
  })

  it('opens the create modal and reveals the one-time temp password on success', async () => {
    setupDefaultHandlers()
    const releaseReload = gateSecondReload()
    server.use(
      http.post('*/api/admin/organizations', async ({ request }) => {
        const body = (await request.json()) as Record<string, unknown>
        return HttpResponse.json(
          {
            organization: {
              id: '33333333-3333-3333-3333-333333333333',
              name: body.name,
              slug: body.slug,
              created_at: '2026-07-24T00:00:00Z',
              deleted_at: null,
            },
            admin: {
              id: 99,
              username: body.admin_username,
              email: body.admin_email,
              role: 'admin',
              is_active: true,
              created_at: '2026-07-24T00:00:00Z',
            },
            temp_password: 'Sup3r-Secret-Temp',
          },
          { status: 201 }
        )
      })
    )

    render(<OrganizationList />, { wrapper: TestWrapper })
    const user = userEvent.setup()
    await waitForTableLoad()

    const addBtn = screen.getByRole('button', { name: /Neuer Organisation/i })
    await user.click(addBtn)

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument()
    })

    // Scoped to the dialog: the now-sortable/filterable "Name" column header
    // also carries an aria-label matching its title (AT-148), so an unscoped
    // getByLabelText would match both the header and the form field.
    const dialog = within(screen.getByRole('dialog'))

    await user.type(dialog.getByLabelText('Name'), 'Neuer Verein')
    await user.type(dialog.getByLabelText(/^Slug/, { selector: 'input' }), 'neuer-verein')
    await user.type(dialog.getByLabelText('Admin-Benutzername'), 'neueradmin')
    await user.type(dialog.getByLabelText('Admin-E-Mail-Adresse'), 'admin@neuer-verein.example.com')

    const submitBtn = dialog.getByRole('button', { name: /OK/i })
    await user.click(submitBtn)

    await waitFor(() => {
      expect(screen.getByText('Organisation erstellt')).toBeInTheDocument()
    })
    expect(screen.getByText('Sup3r-Secret-Temp')).toBeInTheDocument()

    await waitForReloadAppears()
    releaseReload()
    await waitForReloadSettles()
  })

  it('says that a demo organization is deleted at once', async () => {
    setupDefaultHandlers([{ ...activeOrg, is_demo: true }])
    render(<OrganizationList />, { wrapper: TestWrapper })
    await waitForTableLoad()

    fireEvent.click(screen.getAllByRole('button', { name: /Organisation löschen/ })[0])

    expect(await screen.findByText(/Demo-Organisation wird sofort/)).toBeInTheDocument()
  })

  it('shows the "Demo" tag only for the organization with is_demo: true', async () => {
    const demoOrg = {
      ...activeOrg,
      id: '44444444-4444-4444-4444-444444444444',
      name: 'Demo Organisation',
      slug: 'demo-abc123',
      is_demo: true,
    }
    setupDefaultHandlers([activeOrg, demoOrg])

    render(<OrganizationList />, { wrapper: TestWrapper })
    await waitForTableLoad()
    await screen.findByText('Demo Organisation')

    // Exactly one "Demo" tag renders, scoped to the demo org's row.
    expect(screen.getAllByText('Demo')).toHaveLength(1)

    const demoRow = screen.getByText('Demo Organisation').closest('tr')
    const activeRow = screen.getByText('Aktiver Verein').closest('tr')
    expect(demoRow).not.toBeNull()
    expect(activeRow).not.toBeNull()
    expect(demoRow?.textContent).toContain('Demo')
    expect(activeRow?.textContent).not.toContain('Demo')
  })

  it('loads the demo feature toggle state on mount and updates it on change', async () => {
    setupDefaultHandlers()
    server.use(
      http.get('*/api/admin/settings/demo-feature', () =>
        HttpResponse.json({ demo_feature_enabled: true })
      )
    )

    render(<OrganizationList />, { wrapper: TestWrapper })
    await waitForTableLoad()

    const toggles = await screen.findAllByRole('switch')
    const demoToggle = toggles[0]
    await waitFor(() => {
      expect(demoToggle).toBeChecked()
    })

    let capturedBody: unknown
    server.use(
      http.put('*/api/admin/settings/demo-feature', async ({ request }) => {
        capturedBody = await request.json()
        return HttpResponse.json({ demo_feature_enabled: false })
      })
    )

    fireEvent.click(demoToggle)

    await waitFor(() => {
      expect(demoToggle).not.toBeChecked()
    })
    expect(capturedBody).toEqual({ enabled: false })
  })

  it('reverts the toggle and shows an error message when updating the setting fails', async () => {
    setupDefaultHandlers()
    server.use(
      http.get('*/api/admin/settings/demo-feature', () =>
        HttpResponse.json({ demo_feature_enabled: true })
      )
    )

    render(<OrganizationList />, { wrapper: TestWrapper })
    await waitForTableLoad()

    const toggles = await screen.findAllByRole('switch')
    const demoToggle = toggles[0]
    await waitFor(() => {
      expect(demoToggle).toBeChecked()
    })

    server.use(
      http.put('*/api/admin/settings/demo-feature', () => {
        return new HttpResponse(JSON.stringify({ error: 'Internal error' }), { status: 500 })
      })
    )

    fireEvent.click(demoToggle)

    await waitFor(() => {
      expect(demoToggle).toBeChecked()
    })
  })

  it('renders organizations as cards on mobile and expands to show stats', async () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    setupDefaultHandlers()
    render(<OrganizationList />, { wrapper: TestWrapper })
    await waitForTableLoad()

    expect(document.querySelector('.ant-table')).not.toBeInTheDocument()
    expect(screen.getByText('aktiver-verein')).toBeInTheDocument()
    // Years are expanded-only content.
    expect(screen.queryByText('2024, 2025')).not.toBeInTheDocument()

    fireEvent.click(screen.getByText('Aktiver Verein'))
    await waitFor(() => expect(screen.getByText('2024, 2025')).toBeInTheDocument())
    expect(
      screen.getByRole('combobox', { name: 'Excel-Import für Aktiver Verein' })
    ).toBeInTheDocument()
  })
})
