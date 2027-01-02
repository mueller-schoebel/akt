/**
 * Organization Settings Service Unit Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import organizationSettingsService from './organizationSettingsService'
import type { ApiResponse } from '@shared/types'

describe('organizationSettingsService.updateCurrency', () => {
  it('PUTs the new currency and returns the response', async () => {
    // Arrange: MSW handler for PUT /api/organizations/me/currency returning
    // the ApiResponse envelope: { success: true, data: { currency: 'USD' }, message: '...', timestamp: '...' }
    const mockResponse: ApiResponse<{ currency: string }> = {
      success: true,
      data: { currency: 'USD' },
      message: 'Currency updated successfully',
      timestamp: new Date().toISOString(),
    }

    let capturedBody: Record<string, unknown> | null = null

    server.use(
      http.put('*/api/organizations/me/currency', async ({ request }) => {
        capturedBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json(mockResponse)
      })
    )

    // Act
    const result = await organizationSettingsService.updateCurrency('USD')

    // Assert
    expect(result).toEqual({ currency: 'USD' })
    expect(capturedBody).toEqual({ currency: 'USD' })
  })
})

describe('organizationSettingsService retention (AT-208)', () => {
  const retention = {
    customer_retention_months: 24,
    donor_retention_months: null,
    effective_customer_months: 24,
    effective_donor_months: 72,
    default_customer_months: 36,
    default_donor_months: 72,
    min_months: 12,
    max_months: 120,
    affected_customers: 1,
    affected_donors: 0,
    spared_customers_open_prize: 0,
  }

  it('GETs the retention settings', async () => {
    server.use(http.get('*/api/organizations/me/retention', () => HttpResponse.json(retention)))

    expect(await organizationSettingsService.getRetention()).toEqual(retention)
  })

  it('PUTs the new periods', async () => {
    let capturedBody: Record<string, unknown> | null = null
    server.use(
      http.put('*/api/organizations/me/retention', async ({ request }) => {
        capturedBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json(retention)
      })
    )

    const result = await organizationSettingsService.updateRetention({
      customer_retention_months: 24,
      donor_retention_months: null,
    })

    expect(capturedBody).toEqual({ customer_retention_months: 24, donor_retention_months: null })
    expect(result.effective_customer_months).toBe(24)
  })

  it('GETs the preview and keeps 0 (never) apart from null (default)', async () => {
    let query = ''
    server.use(
      http.get('*/api/organizations/me/retention/preview', ({ request }) => {
        query = new URL(request.url).search
        return HttpResponse.json({ shortened: true })
      })
    )

    const preview = await organizationSettingsService.previewRetention({
      customer_retention_months: 0,
      donor_retention_months: null,
    })

    expect(query).toBe('?customer_retention_months=0&donor_retention_months=default')
    expect(preview.shortened).toBe(true)
  })
})
