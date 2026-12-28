import { describe, it, expect } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { I18nextProvider } from 'react-i18next'
import i18n from '@shared/i18n/i18n'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { PlatformStatsPanel } from './PlatformStatsPanel'

/**
 * Test wrapper providing the i18n context PlatformStatsPanel needs.
 * @param props - Wrapper props.
 * @param props.children - Children nodes.
 * @returns The wrapped children.
 */
function TestWrapper({ children }: { children: ReactNode }) {
  return <I18nextProvider i18n={i18n}>{children}</I18nextProvider>
}

describe('PlatformStatsPanel', () => {
  it('renders the three stat tiles with fetched data', async () => {
    server.use(
      http.get('*/api/admin/organizations/platform-stats', () =>
        HttpResponse.json({
          total_customer_accounts: 42,
          cross_org_customer_rate: 0.25,
          active_web_push_subscribers: 30,
        })
      )
    )

    const { container } = render(<PlatformStatsPanel />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByText('42')).toBeInTheDocument()
    })
    // Ant Design's Statistic splits the integer/decimal/suffix parts of a
    // formatted value across separate spans, so a plain getByText('25.0%')
    // never matches a single text node — assert on the rendered text content
    // of the whole panel instead (see testing-dumb-components skill).
    expect(container.textContent).toContain('25.0%')
    expect(screen.getByText('30')).toBeInTheDocument()
  })

  it('shows an error message when the request fails', async () => {
    server.use(
      http.get('*/api/admin/organizations/platform-stats', () => {
        return HttpResponse.json({ error_code: 'auth.super_admin_required' }, { status: 403 })
      })
    )

    render(<PlatformStatsPanel />, { wrapper: TestWrapper })

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument()
    })
  })
})
