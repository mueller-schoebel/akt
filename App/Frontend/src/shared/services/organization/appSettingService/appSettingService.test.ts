/**
 * App Setting Service Unit Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import appSettingService from './appSettingService'

describe('appSettingService', () => {
  describe('demo org PWA default', () => {
    it('GETs the flag from /api/admin/settings/demo-org-pwa-default', async () => {
      server.use(
        http.get('*/api/admin/settings/demo-org-pwa-default', () =>
          HttpResponse.json({ demo_org_pwa_default_enabled: false })
        )
      )

      expect(await appSettingService.getDemoOrgPwaDefaultEnabled()).toBe(false)
    })

    it('PUTs { enabled } and returns the confirmed value', async () => {
      let capturedBody: unknown
      server.use(
        http.put('*/api/admin/settings/demo-org-pwa-default', async ({ request }) => {
          capturedBody = await request.json()
          return HttpResponse.json({ demo_org_pwa_default_enabled: false })
        })
      )

      const result = await appSettingService.setDemoOrgPwaDefaultEnabled(false)

      expect(result).toBe(false)
      expect(capturedBody).toEqual({ enabled: false })
    })
  })

  describe('getDemoFeatureEnabled', () => {
    it('calls GET /api/admin/settings/demo-feature and returns the flag', async () => {
      let capturedUrl = ''
      let capturedMethod = ''
      server.use(
        http.get('*/api/admin/settings/demo-feature', ({ request }) => {
          capturedUrl = request.url
          capturedMethod = request.method
          return HttpResponse.json({ demo_feature_enabled: true })
        })
      )

      const result = await appSettingService.getDemoFeatureEnabled()

      expect(result).toBe(true)
      expect(capturedUrl).toContain('/api/admin/settings/demo-feature')
      expect(capturedMethod).toBe('GET')
    })

    it('returns false when the backend reports the feature disabled', async () => {
      server.use(
        http.get('*/api/admin/settings/demo-feature', () =>
          HttpResponse.json({ demo_feature_enabled: false })
        )
      )

      const result = await appSettingService.getDemoFeatureEnabled()

      expect(result).toBe(false)
    })
  })

  describe('setDemoFeatureEnabled', () => {
    it('calls PUT /api/admin/settings/demo-feature with { enabled } and returns the updated value', async () => {
      let capturedUrl = ''
      let capturedMethod = ''
      let capturedBody: unknown
      server.use(
        http.put('*/api/admin/settings/demo-feature', async ({ request }) => {
          capturedUrl = request.url
          capturedMethod = request.method
          capturedBody = await request.json()
          return HttpResponse.json({ demo_feature_enabled: false })
        })
      )

      const result = await appSettingService.setDemoFeatureEnabled(false)

      expect(result).toBe(false)
      expect(capturedUrl).toContain('/api/admin/settings/demo-feature')
      expect(capturedMethod).toBe('PUT')
      expect(capturedBody).toEqual({ enabled: false })
    })

    it('propagates an error when the caller is not a Super Admin', async () => {
      server.use(
        http.put('*/api/admin/settings/demo-feature', () => {
          return new HttpResponse(
            JSON.stringify({ error: 'Super admin access required', error_code: 'auth.forbidden' }),
            {
              status: 403,
              headers: { 'Content-Type': 'application/json' },
            }
          )
        })
      )

      await expect(appSettingService.setDemoFeatureEnabled(true)).rejects.toThrow()
    })
  })

  describe('getDemoOrgLifetimeMinutes', () => {
    it('calls GET /api/admin/settings/demo-org-lifetime and returns the minutes', async () => {
      let capturedUrl = ''
      let capturedMethod = ''
      server.use(
        http.get('*/api/admin/settings/demo-org-lifetime', ({ request }) => {
          capturedUrl = request.url
          capturedMethod = request.method
          return HttpResponse.json({ demo_org_lifetime_minutes: 60 })
        })
      )

      const result = await appSettingService.getDemoOrgLifetimeMinutes()

      expect(result).toBe(60)
      expect(capturedUrl).toContain('/api/admin/settings/demo-org-lifetime')
      expect(capturedMethod).toBe('GET')
    })
  })

  describe('setDemoOrgLifetimeMinutes', () => {
    it('calls PUT /api/admin/settings/demo-org-lifetime with the minutes and returns the updated value', async () => {
      let capturedUrl = ''
      let capturedMethod = ''
      let capturedBody: unknown
      server.use(
        http.put('*/api/admin/settings/demo-org-lifetime', async ({ request }) => {
          capturedUrl = request.url
          capturedMethod = request.method
          capturedBody = await request.json()
          return HttpResponse.json({ demo_org_lifetime_minutes: 30 })
        })
      )

      const result = await appSettingService.setDemoOrgLifetimeMinutes(30)

      expect(result).toBe(30)
      expect(capturedUrl).toContain('/api/admin/settings/demo-org-lifetime')
      expect(capturedMethod).toBe('PUT')
      expect(capturedBody).toEqual({ demo_org_lifetime_minutes: 30 })
    })

    it('propagates an error when the caller is not a Super Admin', async () => {
      server.use(
        http.put('*/api/admin/settings/demo-org-lifetime', () => {
          return new HttpResponse(
            JSON.stringify({ error: 'Super admin access required', error_code: 'auth.forbidden' }),
            {
              status: 403,
              headers: { 'Content-Type': 'application/json' },
            }
          )
        })
      )

      await expect(appSettingService.setDemoOrgLifetimeMinutes(30)).rejects.toThrow()
    })
  })

  describe('getOrgRetentionDays', () => {
    it('calls GET /api/admin/settings/org-retention-days and returns the days', async () => {
      let capturedUrl = ''
      let capturedMethod = ''
      server.use(
        http.get('*/api/admin/settings/org-retention-days', ({ request }) => {
          capturedUrl = request.url
          capturedMethod = request.method
          return HttpResponse.json({ org_retention_days: 30 })
        })
      )

      const result = await appSettingService.getOrgRetentionDays()

      expect(result).toBe(30)
      expect(capturedUrl).toContain('/api/admin/settings/org-retention-days')
      expect(capturedMethod).toBe('GET')
    })
  })

  describe('setOrgRetentionDays', () => {
    it('calls PUT /api/admin/settings/org-retention-days with the days and returns the updated value', async () => {
      let capturedUrl = ''
      let capturedMethod = ''
      let capturedBody: unknown
      server.use(
        http.put('*/api/admin/settings/org-retention-days', async ({ request }) => {
          capturedUrl = request.url
          capturedMethod = request.method
          capturedBody = await request.json()
          return HttpResponse.json({ org_retention_days: 14 })
        })
      )

      const result = await appSettingService.setOrgRetentionDays(14)

      expect(result).toBe(14)
      expect(capturedUrl).toContain('/api/admin/settings/org-retention-days')
      expect(capturedMethod).toBe('PUT')
      expect(capturedBody).toEqual({ org_retention_days: 14 })
    })

    it('propagates an error when the caller is not a Super Admin', async () => {
      server.use(
        http.put('*/api/admin/settings/org-retention-days', () => {
          return new HttpResponse(
            JSON.stringify({ error: 'Super admin access required', error_code: 'auth.forbidden' }),
            {
              status: 403,
              headers: { 'Content-Type': 'application/json' },
            }
          )
        })
      )

      await expect(appSettingService.setOrgRetentionDays(14)).rejects.toThrow()
    })
  })
})
