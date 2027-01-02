/**
 * BlockService Unit Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import blockService from './blockService'
import type { Block, BlockFormData } from '@shared/types/block'

describe('blockService', () => {
  const mockBlock: Block = {
    id: 1,
    name: 'Test Block',
    notes: 'Test block notes',
    created_at: '2024-01-01T00:00:00Z',
    updated_at: '2024-01-01T00:00:00Z',
  }

  describe('getAllBlocks', () => {
    it('fetches all blocks with default parameters', async () => {
      const mockResponse = {
        blocks: [mockBlock],
        total: 1,
        page: 1,
        per_page: 50,
        total_pages: 1,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/blocks', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      const result = await blockService.getAllBlocks()

      expect(capturedUrl).toContain('/api/blocks')
      expect(result).toEqual(mockResponse)
    })

    it('fetches blocks with custom pagination (AT-176)', async () => {
      const mockResponse = {
        blocks: [mockBlock],
        total: 1,
        page: 2,
        per_page: 25,
        total_pages: 1,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/blocks', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      await blockService.getAllBlocks(2, 25)

      const params = new URL(capturedUrl).searchParams
      expect(params.get('page')).toBe('2')
      expect(params.get('per_page')).toBe('25')
    })

    it('fetches blocks with search and sort parameters (AT-176)', async () => {
      const mockResponse = {
        blocks: [mockBlock],
        total: 1,
        page: 1,
        per_page: 50,
        total_pages: 1,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/blocks', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      await blockService.getAllBlocks(1, 50, 'Woche', undefined, 'start_day', 'desc')

      const params = new URL(capturedUrl).searchParams
      expect(params.get('search')).toBe('Woche')
      expect(params.get('sort_by')).toBe('start_day')
      expect(params.get('sort_order')).toBe('desc')
    })
  })

  describe('getAllBlocksUnpaged', () => {
    it('walks every page and returns all blocks in order', async () => {
      const requestedPages: string[] = []
      server.use(
        http.get('*/api/blocks', ({ request }) => {
          const params = new URL(request.url).searchParams
          const page = Number(params.get('page'))
          requestedPages.push(`${page}:${params.get('per_page')}`)
          return HttpResponse.json({
            blocks: [{ id: page, name: `B${page}`, start_day: 1, end_day: 24 }],
            total: 2,
            page,
            per_page: 100,
            total_pages: 2,
          })
        })
      )

      const result = await blockService.getAllBlocksUnpaged()

      expect(result.map((b) => b.id)).toEqual([1, 2])
      expect(requestedPages).toEqual(['1:100', '2:100'])
    })
  })

  describe('getBlockById', () => {
    it('fetches block by id', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/blocks/1', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockBlock)
        })
      )

      const result = await blockService.getBlockById(1)

      expect(capturedUrl).toContain('/api/blocks/1')
      expect(result).toEqual(mockBlock)
    })
  })

  describe('createBlock', () => {
    it('creates block with name only', async () => {
      const blockData: BlockFormData = {
        name: 'New Block',
      }

      let capturedBody: unknown = null
      let capturedUrl = ''
      server.use(
        http.post('*/api/blocks', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockBlock)
        })
      )

      const result = await blockService.createBlock(blockData)

      expect(capturedUrl).toContain('/api/blocks')
      expect(capturedBody).toEqual(blockData)
      expect(result).toEqual(mockBlock)
    })

    it('creates block with name and notes', async () => {
      const blockData: BlockFormData = {
        name: 'New Block',
        notes: 'Some notes about this block',
      }

      const mockCreated = { ...mockBlock, ...blockData }
      let capturedBody: unknown = null
      let capturedUrl = ''
      server.use(
        http.post('*/api/blocks', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockCreated)
        })
      )

      const result = await blockService.createBlock(blockData)

      expect(capturedUrl).toContain('/api/blocks')
      expect(capturedBody).toEqual(blockData)
      expect(result.name).toBe('New Block')
      expect(result.notes).toBe('Some notes about this block')
    })
  })

  describe('updateBlock', () => {
    it('updates block name', async () => {
      const updateData: Partial<BlockFormData> = {
        name: 'Updated Block',
      }

      const mockUpdated = { ...mockBlock, ...updateData }
      let capturedBody: unknown = null
      let capturedUrl = ''
      server.use(
        http.put('*/api/blocks/1', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockUpdated)
        })
      )

      const result = await blockService.updateBlock(1, updateData)

      expect(capturedUrl).toContain('/api/blocks/1')
      expect(capturedBody).toEqual(updateData)
      expect(result.name).toBe('Updated Block')
    })

    it('updates block notes', async () => {
      const updateData: Partial<BlockFormData> = {
        notes: 'Updated notes',
      }

      const mockUpdated = { ...mockBlock, ...updateData }
      let capturedBody: unknown = null
      let capturedUrl = ''
      server.use(
        http.put('*/api/blocks/1', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockUpdated)
        })
      )

      const result = await blockService.updateBlock(1, updateData)

      expect(capturedUrl).toContain('/api/blocks/1')
      expect(capturedBody).toEqual(updateData)
      expect(result.notes).toBe('Updated notes')
    })

    it('clears block notes', async () => {
      const updateData: Partial<BlockFormData> = {
        notes: '',
      }

      const mockUpdated = { ...mockBlock, notes: undefined }
      let capturedBody: unknown = null
      let capturedUrl = ''
      server.use(
        http.put('*/api/blocks/1', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockUpdated)
        })
      )

      const result = await blockService.updateBlock(1, updateData)

      expect(capturedUrl).toContain('/api/blocks/1')
      expect(capturedBody).toEqual(updateData)
      expect(result.notes).toBeUndefined()
    })
  })

  describe('deleteBlock', () => {
    it('deletes block', async () => {
      let capturedUrl = ''
      server.use(
        http.delete('*/api/blocks/1', ({ request }) => {
          capturedUrl = request.url
          return new HttpResponse(null, { status: 204 })
        })
      )

      await blockService.deleteBlock(1)

      expect(capturedUrl).toContain('/api/blocks/1')
    })
  })
})
