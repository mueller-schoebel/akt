/**
 * Draw Service Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import drawService from './drawService'
import type { DrawResult, DrawAssignment } from '@shared/types/draw'

describe('drawService', () => {
  const mockDrawResult: DrawResult = {
    id: 1,
    year: 2024,
    draw_at: '2024-11-23T18:00:00Z',
    results: {
      assignments: [],
      statistics: {
        total_prizes: 10,
        assigned_prizes: 10,
        unassigned_prizes: 0,
        unique_winners: 8,
        double_winners: 2,
        triple_winners: 0,
      },
    },
  }

  const mockAssignment: DrawAssignment = {
    id: 10,
    draw_result_id: 1,
    item_id: 5,
    winning_number: 123,
    draw_date: '2024-12-01',
    quantity: 1,
    status: 'offen',
    notes: 'None',
    delivery_method: 'DPD',
    item: {
      id: 5,
      name: 'Item 5',
      year: 2024,
      quantity: 1,
      unit_price: 10,
      raffle_start_day: 1,
      raffle_end_day: 24,
    },
  }

  describe('executeDraw', () => {
    it('should trigger draw execution and return results', async () => {
      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.post('*/api/draws/2024', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockDrawResult)
        })
      )

      const result = await drawService.executeDraw(2024, { force: true })

      expect(capturedUrl).toContain('/api/draws/2024')
      expect(capturedBody).toEqual({ force: true })
      expect(result).toEqual(mockDrawResult)
    })
  })

  describe('getLatestDraw', () => {
    it('should fetch the latest draw result successfully', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/draws/2024/latest', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockDrawResult)
        })
      )

      const result = await drawService.getLatestDraw(2024)

      expect(capturedUrl).toContain('/api/draws/2024/latest')
      expect(result).toEqual(mockDrawResult)
    })

    it('should return null when draw does not exist (404)', async () => {
      server.use(
        http.get('*/api/draws/2024/latest', () => {
          return new HttpResponse(JSON.stringify({ error: 'Not Found' }), {
            status: 404,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      const result = await drawService.getLatestDraw(2024)

      expect(result).toBeNull()
    })

    it('should rethrow non-404 errors', async () => {
      server.use(
        http.get('*/api/draws/2024/latest', () => {
          return new HttpResponse(JSON.stringify({ error: 'Internal Server Error' }), {
            status: 500,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      await expect(drawService.getLatestDraw(2024)).rejects.toThrow('Internal Server Error')
    })
  })

  describe('getAllDraws', () => {
    it('should retrieve draw history list', async () => {
      const response = { draws: [mockDrawResult] }
      let capturedUrl = ''
      server.use(
        http.get('*/api/draws/2024/all', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(response)
        })
      )

      const result = await drawService.getAllDraws(2024)

      expect(capturedUrl).toContain('/api/draws/2024/all')
      expect(result).toEqual(response)
    })
  })

  describe('getDrawById', () => {
    it('should fetch specific draw result', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/draws/id/1', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockDrawResult)
        })
      )

      const result = await drawService.getDrawById(1)

      expect(capturedUrl).toContain('/api/draws/id/1')
      expect(result).toEqual(mockDrawResult)
    })

    it('should return null on 404 error', async () => {
      server.use(
        http.get('*/api/draws/id/1', () => {
          return new HttpResponse(JSON.stringify({ error: 'Not Found' }), {
            status: 404,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      const result = await drawService.getDrawById(1)

      expect(result).toBeNull()
    })

    it('should rethrow other errors', async () => {
      server.use(
        http.get('*/api/draws/id/1', () => {
          return new HttpResponse(JSON.stringify({ error: 'Unauthorized' }), {
            status: 401,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      await expect(drawService.getDrawById(1)).rejects.toThrow('Unauthorized')
    })
  })

  describe('updateAssignment', () => {
    it('should patch draw assignment updates', async () => {
      const updates = { status: 'verteilt' as const, notes: 'Delivered' }
      const updatedAssignment = { ...mockAssignment, ...updates }
      let capturedUrl = ''
      let capturedBody: unknown = null

      server.use(
        http.patch('*/api/draw-assignments/10', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(updatedAssignment)
        })
      )

      const result = await drawService.updateAssignment(10, updates)

      expect(capturedUrl).toContain('/api/draw-assignments/10')
      expect(capturedBody).toEqual(updates)
      expect(result).toEqual(updatedAssignment)
    })
  })

  describe('acceptPendingChange', () => {
    it('should POST to accept-change and return the updated assignment', async () => {
      let capturedUrl = ''
      server.use(
        http.post('*/api/draw-assignments/10/accept-change', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockAssignment)
        })
      )

      const result = await drawService.acceptPendingChange(10)

      expect(capturedUrl).toContain('/api/draw-assignments/10/accept-change')
      expect(result).toEqual(mockAssignment)
    })
  })

  describe('rejectPendingChange', () => {
    it('should POST to reject-change and return the updated assignment', async () => {
      let capturedUrl = ''
      server.use(
        http.post('*/api/draw-assignments/10/reject-change', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockAssignment)
        })
      )

      const result = await drawService.rejectPendingChange(10)

      expect(capturedUrl).toContain('/api/draw-assignments/10/reject-change')
      expect(result).toEqual(mockAssignment)
    })
  })
})
