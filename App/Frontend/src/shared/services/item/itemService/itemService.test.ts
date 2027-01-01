/**
 * ItemService Unit Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import itemService from './itemService'
import type { Item, ItemFormData } from '@shared/types/item'

describe('itemService', () => {
  const mockItem: Item = {
    id: 1,
    name: 'Test Item',
    quantity: 10,
    donator_id: 1,
    donator: {
      id: 1,
      name: 'Test Donator',
      street: 'Test Street',
      house_number: '1',
      city: 'Test City',
      postal_code: '12345',
      has_logo: false,
      raffle_items_on_single_day: false,
      created_at: '2024-01-01T00:00:00Z',
      updated_at: '2024-01-01T00:00:00Z',
    },
    raffle_start_day: 1,
    raffle_end_day: 24,
    year: 2024,
    unit_price: 99.99,
    notes: 'Test notes',
    block_assignments: [],
    total_price: 999.9,
    assigned_quantity: 0,
    available_quantity: 10,
    created_at: '2024-01-01T00:00:00Z',
    updated_at: '2024-01-01T00:00:00Z',
  }

  describe('getAllItems', () => {
    it('fetches all items with default parameters', async () => {
      const mockResponse = {
        items: [mockItem],
        total: 1,
        page: 1,
        per_page: 50,
        total_pages: 1,
        year: 2024,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/items', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      const result = await itemService.getAllItems()
      const url = new URL(capturedUrl)

      expect(url.pathname + url.search).toBe('/api/items?page=1&per_page=50')
      expect(result).toEqual(mockResponse)
    })

    it('fetches items with search parameter', async () => {
      const mockResponse = {
        items: [mockItem],
        total: 1,
        page: 1,
        per_page: 50,
        total_pages: 1,
        year: 2024,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/items', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      await itemService.getAllItems(1, 50, 'test')
      const url = new URL(capturedUrl)

      expect(url.pathname + url.search).toBe('/api/items?page=1&per_page=50&search=test')
    })

    it('fetches items with year parameter', async () => {
      const mockResponse = {
        items: [mockItem],
        total: 1,
        page: 1,
        per_page: 50,
        total_pages: 1,
        year: 2023,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/items', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      await itemService.getAllItems(1, 50, undefined, 2023)
      const url = new URL(capturedUrl)

      expect(url.pathname + url.search).toBe('/api/items?page=1&per_page=50&year=2023')
    })
  })

  describe('getItemById', () => {
    it('fetches item by id', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/items/1', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockItem)
        })
      )

      const result = await itemService.getItemById(1)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/items/1')
      expect(result).toEqual(mockItem)
    })
  })

  describe('createItem', () => {
    it('creates item without block assignments', async () => {
      const itemData: ItemFormData = {
        name: 'New Item',
        quantity: 5,
        donator_id: 1,
        raffle_start_day: 1,
        raffle_end_day: 24,
        year: 2024,
        unit_price: 49.99,
        notes: 'New item notes',
      }

      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.post('*/api/items', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockItem)
        })
      )

      const result = await itemService.createItem(itemData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/items')
      expect(capturedBody).toEqual(itemData)
      expect(result).toEqual(mockItem)
    })

    it('creates item with block assignments', async () => {
      const itemData: ItemFormData = {
        name: 'New Item',
        quantity: 5,
        donator_id: 1,
        raffle_start_day: 1,
        raffle_end_day: 24,
        year: 2024,
        unit_price: 49.99,
        block_assignments: [
          { block_id: 1, quantity: 3 },
          { block_id: 2, quantity: 2 },
        ],
      }

      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.post('*/api/items', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockItem)
        })
      )

      const result = await itemService.createItem(itemData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/items')
      expect(capturedBody).toEqual(itemData)
      expect(result).toEqual(mockItem)
    })
  })

  describe('updateItem', () => {
    it('updates item', async () => {
      const updateData: Partial<ItemFormData> = {
        name: 'Updated Item',
        quantity: 15,
      }

      const mockUpdated = { ...mockItem, ...updateData }
      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.put('*/api/items/1', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockUpdated)
        })
      )

      const result = await itemService.updateItem(1, updateData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/items/1')
      expect(capturedBody).toEqual(updateData)
      expect(result.name).toBe('Updated Item')
      expect(result.quantity).toBe(15)
    })

    it('updates item with block assignments', async () => {
      const updateData: Partial<ItemFormData> = {
        name: 'Updated Item',
        block_assignments: [{ block_id: 1, quantity: 5 }],
      }

      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.put('*/api/items/1', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockItem)
        })
      )

      await itemService.updateItem(1, updateData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/items/1')
      expect(capturedBody).toEqual(updateData)
    })
  })

  describe('deleteItem', () => {
    it('deletes item', async () => {
      let capturedUrl = ''
      server.use(
        http.delete('*/api/items/1', ({ request }) => {
          capturedUrl = request.url
          return new HttpResponse(null, { status: 204 })
        })
      )

      await itemService.deleteItem(1)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/items/1')
    })
  })

  describe('addBlockAssignment', () => {
    it('adds block assignment to item', async () => {
      const assignmentData = { block_id: 1, quantity: 3 }
      const mockAssignment = {
        id: 1,
        item_id: 1,
        block_id: 1,
        block_name: 'Test Block',
        quantity: 3,
        created_at: '2024-01-01T00:00:00Z',
      }

      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.post('*/api/items/1/blocks', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockAssignment)
        })
      )

      const result = await itemService.addBlockAssignment(
        1,
        assignmentData.block_id,
        assignmentData.quantity
      )
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/items/1/blocks')
      expect(capturedBody).toEqual(assignmentData)
      expect(result).toEqual(mockAssignment)
    })
  })

  describe('removeBlockAssignment', () => {
    it('removes block assignment', async () => {
      let capturedUrl = ''
      server.use(
        http.delete('*/api/items/blocks/1', ({ request }) => {
          capturedUrl = request.url
          return new HttpResponse(null, { status: 204 })
        })
      )

      await itemService.removeBlockAssignment(1)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/items/blocks/1')
    })
  })

  describe('getItemsByDonator', () => {
    it('fetches items by donator id', async () => {
      const mockResponse = {
        items: [mockItem],
        total: 1,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/items/donator/1', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      const result = await itemService.getItemsByDonator(1)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/items/donator/1')
      expect(result).toEqual(mockResponse.items)
    })

    it('fetches items by donator with year filter', async () => {
      const mockResponse = {
        items: [mockItem],
        total: 1,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/items/donator/1', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockResponse)
        })
      )

      const result = await itemService.getItemsByDonator(1, 2023)
      const url = new URL(capturedUrl)

      expect(url.pathname + url.search).toBe('/api/items/donator/1?year=2023')
      expect(result).toEqual(mockResponse.items)
    })
  })
})
