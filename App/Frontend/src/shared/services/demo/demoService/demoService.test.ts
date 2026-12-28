/**
 * Demo Service Unit Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import demoService from './demoService'
import type { DemoStartResponse } from '@shared/types/auth'

describe('demoService', () => {
  describe('start', () => {
    it('should call POST /api/demo/start and return tokens, user, and expiry', async () => {
      const mockResponse: DemoStartResponse = {
        message: 'Demo started',
        access_token: 'demo_access_token',
        user: {
          id: 42,
          username: 'demo-admin',
          email: 'demo@example.invalid',
          role: 'admin',
          is_active: true,
          created_at: '2026-07-26T10:00:00Z',
          organization_id: 'org-demo-1',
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

      const result = await demoService.start()

      expect(result).toEqual(mockResponse)
      expect(capturedUrl).toContain('/api/demo/start')
      expect(capturedMethod).toBe('POST')
    })

    it('should propagate an error when the feature is disabled', async () => {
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

      await expect(demoService.start()).rejects.toThrow()
    })
  })
})
