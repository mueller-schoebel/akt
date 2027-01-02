import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import retentionDefaultsService from './retentionDefaultsService'

describe('retentionDefaultsService (AT-208)', () => {
  it('GETs and PUTs the platform defaults', async () => {
    let captured: Record<string, unknown> | null = null
    server.use(
      http.get('*/api/admin/settings/retention-defaults', () =>
        HttpResponse.json({ customer_retention_months: 36, donor_retention_months: 72 })
      ),
      http.put('*/api/admin/settings/retention-defaults', async ({ request }) => {
        captured = (await request.json()) as Record<string, unknown>
        return HttpResponse.json(captured)
      })
    )

    expect(await retentionDefaultsService.getRetentionDefaults()).toEqual({
      customer_retention_months: 36,
      donor_retention_months: 72,
    })
    const saved = await retentionDefaultsService.setRetentionDefaults({
      customer_retention_months: 48,
      donor_retention_months: 0,
    })
    expect(captured).toEqual({ customer_retention_months: 48, donor_retention_months: 0 })
    expect(saved.donor_retention_months).toBe(0)
  })

  it('GETs the preview with both values, also 0', async () => {
    let query = ''
    server.use(
      http.get('*/api/admin/settings/retention-defaults/preview', ({ request }) => {
        query = new URL(request.url).search
        return HttpResponse.json({ shortened: false })
      })
    )

    const preview = await retentionDefaultsService.previewRetentionDefaults({
      customer_retention_months: 48,
      donor_retention_months: 0,
    })
    expect(query).toBe('?customer_retention_months=48&donor_retention_months=0')
    expect(preview.shortened).toBe(false)
  })
})
