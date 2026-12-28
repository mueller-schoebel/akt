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
 * Test wrapper providing the i18n and Ant Design `App` context (message/modal hooks).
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

const expiring = {
  id: '22222222-2222-2222-2222-222222222222',
  name: 'Alter Verein',
  slug: 'alter-verein',
  deleted_at: '2026-09-10T08:00:00',
}

describe('PlatformSettingsBar org retention confirmation (AT-216)', () => {
  let putBodies: unknown[] = []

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

  const setup = (organizations: unknown[]) => {
    putBodies = []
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
      http.get('*/api/admin/settings/demo-org-pwa-default', () =>
        HttpResponse.json({ demo_org_pwa_default_enabled: true })
      ),
      http.get('*/api/admin/settings/org-retention-days', () =>
        HttpResponse.json({ org_retention_days: 30 })
      ),
      http.get('*/api/admin/settings/org-retention-days/preview', () =>
        HttpResponse.json({ days: 7, organizations })
      ),
      http.put('*/api/admin/settings/org-retention-days', async ({ request }) => {
        const body = (await request.json()) as { org_retention_days: number }
        putBodies.push(body)
        return HttpResponse.json(body)
      })
    )
    render(
      <TestWrapper>
        <PlatformSettingsBar t={i18n.getFixedT(i18n.language, 'shared')} locale="de-DE" />
      </TestWrapper>
    )
  }

  const changeTo = async (value: string) => {
    const input = await screen.findByLabelText('Aufbewahrungsfrist (Tage)')
    await waitFor(() => expect(input).toHaveValue('30'))
    fireEvent.change(input, { target: { value } })
    fireEvent.blur(input)
  }

  it('lists the organizations that would be deleted and saves only after confirming', async () => {
    setup([expiring])

    await changeTo('7')

    expect(await screen.findByText('Alter Verein')).toBeInTheDocument()
    expect(putBodies).toHaveLength(0)

    fireEvent.click(screen.getByRole('button', { name: 'Endgültig löschen lassen' }))

    await waitFor(() => expect(putBodies).toEqual([{ org_retention_days: 7 }]))
  })

  it('does not save when the confirmation is cancelled', async () => {
    setup([expiring])

    await changeTo('7')
    await screen.findByText('Alter Verein')
    fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }))

    await waitFor(() => expect(screen.queryByText('Alter Verein')).not.toBeInTheDocument())
    expect(putBodies).toHaveLength(0)
    expect(screen.getByLabelText('Aufbewahrungsfrist (Tage)')).toHaveValue('30')
  })

  it('saves directly when no organization would be deleted', async () => {
    setup([])

    await changeTo('45')

    await waitFor(() => expect(putBodies).toEqual([{ org_retention_days: 45 }]))
  })
})
