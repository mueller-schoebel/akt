import { describe, it, expect, beforeAll } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import { App } from 'antd'
import { http, HttpResponse } from 'msw'
import i18n from '@shared/i18n/i18n'
import { server } from '@/tests/mswServer'
import { PlatformSettingsBar } from './PlatformSettingsBar'

/**
 * Test wrapper providing the i18n and Ant Design `App` context.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return (
    <I18nextProvider i18n={i18n}>
      <App>{children}</App>
    </I18nextProvider>
  )
}

describe('PlatformSettingsBar demo-org PWA default (AT-233)', () => {
  beforeAll(() => {
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: (query: string) => ({
        matches: false,
        media: query,
        addListener: () => undefined,
        removeListener: () => undefined,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
        dispatchEvent: () => false,
      }),
    })
  })

  it('loads the current value and persists a toggle', async () => {
    const putBodies: unknown[] = []
    server.use(
      http.get('*/api/admin/settings/demo-feature', () =>
        HttpResponse.json({ demo_feature_enabled: true })
      ),
      http.get('*/api/admin/settings/xlsx-import', () =>
        HttpResponse.json({ xlsx_import_enabled: false })
      ),
      http.get('*/api/admin/settings/demo-org-lifetime', () =>
        HttpResponse.json({ demo_org_lifetime_minutes: 60 })
      ),
      http.get('*/api/admin/settings/org-retention-days', () =>
        HttpResponse.json({ org_retention_days: 30 })
      ),
      http.get('*/api/admin/settings/demo-org-pwa-default', () =>
        HttpResponse.json({ demo_org_pwa_default_enabled: true })
      ),
      http.put('*/api/admin/settings/demo-org-pwa-default', async ({ request }) => {
        const body = (await request.json()) as { enabled: boolean }
        putBodies.push(body)
        return HttpResponse.json({ demo_org_pwa_default_enabled: body.enabled })
      })
    )
    render(
      <TestWrapper>
        <PlatformSettingsBar t={i18n.getFixedT(i18n.language, 'shared')} locale="de-DE" />
      </TestWrapper>
    )

    const toggle = await screen.findByRole('switch', {
      name: 'PWA für neue Demo-Organisationen aktiv',
    })
    await waitFor(() => expect(toggle).toBeChecked())

    fireEvent.click(toggle)

    await waitFor(() => expect(putBodies).toEqual([{ enabled: false }]))
    await waitFor(() => expect(toggle).not.toBeChecked())
    expect(
      await screen.findByText('Kunden-PWA für neue Demo-Organisationen wurde deaktiviert')
    ).toBeInTheDocument()
  })
})
