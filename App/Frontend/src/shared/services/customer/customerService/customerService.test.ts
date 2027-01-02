/**
 * Customer Service Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import customerService from './customerService'
import type { Customer, CustomerFormData, CustomerListResponse } from '@shared/types'

describe('customerService', () => {
  const mockCustomer: Customer = {
    id: 42,
    first_name: 'Max',
    last_name: 'Mustermann',
    email: 'max@test.example.com',
    phone: '+49 123 4567890',
    street: 'Hauptstr 1',
    city: 'Berlin',
    postal_code: '10115',
    notes: 'Test customer',
    winning_numbers: [],
    created_at: '2025-11-23T18:00:00Z',
    updated_at: '2025-11-23T18:00:00Z',
  }

  const mockFormData: CustomerFormData = {
    first_name: 'Max',
    last_name: 'Mustermann',
    email: 'max@test.example.com',
  }

  describe('getAllCustomers', () => {
    it('should fetch all customers with default pagination', async () => {
      const responseList: CustomerListResponse = {
        customers: [mockCustomer],
        total: 1,
        page: 1,
        per_page: 50,
        total_pages: 1,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/customers', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(responseList)
        })
      )

      const result = await customerService.getAllCustomers()

      expect(capturedUrl).toContain('/api/customers?page=1&per_page=50')
      expect(result).toEqual(responseList)
    })

    it('should append search and year params when provided', async () => {
      const responseList: CustomerListResponse = {
        customers: [mockCustomer],
        total: 1,
        page: 2,
        per_page: 10,
        total_pages: 1,
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/customers', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(responseList)
        })
      )

      await customerService.getAllCustomers(2, 10, 'Max', 2024)

      expect(capturedUrl).toContain('page=2')
      expect(capturedUrl).toContain('per_page=10')
      expect(capturedUrl).toContain('search=Max')
      expect(capturedUrl).toContain('year=2024')
    })
  })

  describe('getCustomerById', () => {
    it('should fetch a single customer by id', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/customers/42', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockCustomer)
        })
      )

      const result = await customerService.getCustomerById(42)

      expect(capturedUrl).toContain('/api/customers/42')
      expect(result).toEqual(mockCustomer)
    })
  })

  describe('createCustomer', () => {
    it('should post data and return the created customer', async () => {
      let capturedBody: unknown = null
      let capturedUrl = ''
      server.use(
        http.post('*/api/customers', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(mockCustomer)
        })
      )

      const result = await customerService.createCustomer(mockFormData)

      expect(capturedUrl).toContain('/api/customers')
      expect(capturedBody).toEqual(mockFormData)
      expect(result).toEqual(mockCustomer)
    })
  })

  describe('updateCustomer', () => {
    it('should put updated data and return updated customer', async () => {
      const updatedCustomer = { ...mockCustomer, first_name: 'Maximilian' }
      let capturedBody: unknown = null
      let capturedUrl = ''
      server.use(
        http.put('*/api/customers/42', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(updatedCustomer)
        })
      )

      const result = await customerService.updateCustomer(42, { first_name: 'Maximilian' })

      expect(capturedUrl).toContain('/api/customers/42')
      expect(capturedBody).toEqual({ first_name: 'Maximilian' })
      expect(result).toEqual(updatedCustomer)
    })
  })

  describe('deleteCustomer', () => {
    it('should delete a customer by id', async () => {
      let capturedUrl = ''
      server.use(
        http.delete('*/api/customers/42', ({ request }) => {
          capturedUrl = request.url
          return new HttpResponse(null, { status: 204 })
        })
      )

      await customerService.deleteCustomer(42)

      expect(capturedUrl).toContain('/api/customers/42')
    })
  })

  describe('addWinningNumber', () => {
    it('should post winning number and retrieve updated customer', async () => {
      const winningNumberData = { number: 100, year: 2024 }
      const updatedCustomer = {
        ...mockCustomer,
        winning_numbers: [{ id: 1, number: 100, year: 2024, customer_id: 42 }],
      }

      let capturedPostUrl = ''
      let capturedPostLength = 0
      let capturedGetUrl = ''
      let capturedBody: unknown = null

      server.use(
        http.post('*/api/customers/42/winning-numbers', async ({ request }) => {
          capturedPostUrl = request.url
          capturedBody = await request.json()
          capturedPostLength++
          return new HttpResponse(null, { status: 201 })
        }),
        http.get('*/api/customers/42', ({ request }) => {
          capturedGetUrl = request.url
          return HttpResponse.json(updatedCustomer)
        })
      )

      const result = await customerService.addWinningNumber(42, winningNumberData)

      expect(capturedPostUrl).toContain('/api/customers/42/winning-numbers')
      expect(capturedBody).toEqual(winningNumberData)
      expect(capturedGetUrl).toContain('/api/customers/42')
      expect(capturedPostLength).toBe(1)
      expect(result).toEqual(updatedCustomer)
    })
  })

  describe('removeWinningNumber', () => {
    it('should delete a winning number by id', async () => {
      let capturedUrl = ''
      server.use(
        http.delete('*/api/customers/winning-numbers/15', ({ request }) => {
          capturedUrl = request.url
          return new HttpResponse(null, { status: 204 })
        })
      )

      await customerService.removeWinningNumber(15)

      expect(capturedUrl).toContain('/api/customers/winning-numbers/15')
    })
  })

  describe('getCustomersByYear', () => {
    it('should return mapped customers list', async () => {
      const winningNumbersResponse = [
        { id: 1, number: 10, year: 2024, customer_id: 42, customer: mockCustomer },
        { id: 2, number: 11, year: 2024, customer_id: 42, customer: mockCustomer },
      ]

      let capturedUrl = ''
      server.use(
        http.get('*/api/customers/winning-numbers/year/2024', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(winningNumbersResponse)
        })
      )

      const result = await customerService.getCustomersByYear(2024)

      expect(capturedUrl).toContain('/api/customers/winning-numbers/year/2024')
      expect(result).toEqual([mockCustomer])
    })
  })

  describe('acceptContactChange', () => {
    it('posts to the accept-contact-change endpoint and returns the updated customer', async () => {
      const updated = { ...mockCustomer, pending_contact_change: null }
      let capturedUrl = ''
      server.use(
        http.post('*/api/customers/42/accept-contact-change', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(updated)
        })
      )

      const result = await customerService.acceptContactChange(42)

      expect(capturedUrl).toContain('/api/customers/42/accept-contact-change')
      expect(result).toEqual(updated)
    })
  })

  describe('rejectContactChange', () => {
    it('posts to the reject-contact-change endpoint and returns the updated customer', async () => {
      const updated = { ...mockCustomer, pending_contact_change: null }
      let capturedUrl = ''
      server.use(
        http.post('*/api/customers/42/reject-contact-change', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(updated)
        })
      )

      const result = await customerService.rejectContactChange(42)

      expect(capturedUrl).toContain('/api/customers/42/reject-contact-change')
      expect(result).toEqual(updated)
    })
  })

  describe('findCustomerByWinningNumber', () => {
    it('should return customer when found', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/customers/winning-numbers/search', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(mockCustomer)
        })
      )

      const result = await customerService.findCustomerByWinningNumber(10, 2024)

      expect(capturedUrl).toContain('number=10')
      expect(capturedUrl).toContain('year=2024')
      expect(result).toEqual(mockCustomer)
    })

    it('should return null when api throws', async () => {
      server.use(
        http.get('*/api/customers/winning-numbers/search', () => {
          return new HttpResponse(null, { status: 404 })
        })
      )

      const result = await customerService.findCustomerByWinningNumber(10, 2024)

      expect(result).toBeNull()
    })
  })
})
