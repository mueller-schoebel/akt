/**
 * DonatorService Unit Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import donatorService from './donatorService'
import type { Donator } from '@shared/types/donator'

describe('donatorService', () => {
  const mockDonator: Donator = {
    id: 1,
    name: 'Test Donator',
    has_logo: false,
    raffle_items_on_single_day: false,
    created_at: '2024-01-01T00:00:00Z',
    updated_at: '2024-01-01T00:00:00Z',
  }

  describe('getAllDonatorsUnpaged', () => {
    it('walks every page and returns all donators in order', async () => {
      const requestedPages: string[] = []
      server.use(
        http.get('*/api/donators', ({ request }) => {
          const params = new URL(request.url).searchParams
          const page = Number(params.get('page'))
          requestedPages.push(`${page}:${params.get('per_page')}`)
          return HttpResponse.json({
            donators: [{ ...mockDonator, id: page, name: `D${page}` }],
            total: 3,
            page,
            per_page: 100,
            total_pages: 3,
          })
        })
      )

      const result = await donatorService.getAllDonatorsUnpaged()

      expect(result.map((d) => d.id)).toEqual([1, 2, 3])
      expect(requestedPages).toEqual(['1:100', '2:100', '3:100'])
    })
  })

  describe('uploadDonatorLogo', () => {
    it('posts multipart form data and returns the updated donator', async () => {
      let capturedUrl = ''
      server.use(
        http.post('*/api/donators/1/logo', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json({ ...mockDonator, has_logo: true })
        })
      )

      const file = new File(['x'], 'logo.png', { type: 'image/png' })
      const result = await donatorService.uploadDonatorLogo(1, file)

      expect(capturedUrl).toContain('/api/donators/1/logo')
      expect(result.has_logo).toBe(true)
    })
  })

  describe('deleteDonatorLogo', () => {
    it('sends a DELETE request', async () => {
      let capturedUrl = ''
      server.use(
        http.delete('*/api/donators/1/logo', ({ request }) => {
          capturedUrl = request.url
          return new HttpResponse(null, { status: 204 })
        })
      )

      await expect(donatorService.deleteDonatorLogo(1)).resolves.toBeUndefined()
      expect(capturedUrl).toContain('/api/donators/1/logo')
    })
  })

  describe('getDonatorLogoBlob', () => {
    it('fetches the logo as a blob', async () => {
      server.use(
        http.get('*/api/donators/1/logo', () => new HttpResponse(new Blob(['x']), { status: 200 }))
      )

      const blob = await donatorService.getDonatorLogoBlob(1)

      expect(blob).toBeInstanceOf(Blob)
    })
  })
})
