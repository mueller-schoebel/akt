/**
 * Year Metadata Service Tests
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import yearMetadataService from './yearMetadataService'
import type { YearMetadata, YearMetadataFormData, ApiResponse } from '@shared/types'

describe('YearMetadataService', () => {
  const mockYear = 2025
  const mockMetadata: YearMetadata = {
    id: 1,
    year: 2025,
    highest_ticket_number: 5000,
    max_double_winners: 3,
    max_triple_winners: 1,
    created_at: '2025-11-23T18:00:00Z',
    updated_at: '2025-11-23T18:00:00Z',
  }

  const mockFormData: YearMetadataFormData = {
    highest_ticket_number: 5000,
    max_double_winners: 3,
    max_triple_winners: 1,
  }

  describe('getMetadata', () => {
    it('should fetch metadata for a specific year', async () => {
      const response: ApiResponse<YearMetadata> = {
        data: mockMetadata,
        message: 'Success',
        success: true,
        timestamp: new Date().toISOString(),
      }

      let capturedUrl = ''
      server.use(
        http.get('*/api/years/2025/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(response)
        })
      )

      const result = await yearMetadataService.getMetadata(mockYear)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/years/2025/metadata')
      expect(result).toEqual(mockMetadata)
    })

    it('should return null when metadata does not exist (404)', async () => {
      server.use(
        http.get('*/api/years/2025/metadata', () => {
          return new HttpResponse(JSON.stringify({ error: 'Not Found' }), {
            status: 404,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      const result = await yearMetadataService.getMetadata(mockYear)

      expect(result).toBeNull()
    })

    it('should return null when the backend reports year_metadata.not_found', async () => {
      server.use(
        http.get('*/api/years/2025/metadata', () => {
          return new HttpResponse(
            JSON.stringify({
              error: 'Metadata for year 2025 not found',
              error_code: 'year_metadata.not_found',
            }),
            { status: 404, headers: { 'Content-Type': 'application/json' } }
          )
        })
      )

      const result = await yearMetadataService.getMetadata(mockYear)

      expect(result).toBeNull()
    })

    it('should not treat a non-404 error as not-found just because its message says so', async () => {
      server.use(
        http.get('*/api/years/2025/metadata', () => {
          return new HttpResponse(
            JSON.stringify({ error: 'Data not found while loading', error_code: 'system.internal_error' }),
            { status: 500, headers: { 'Content-Type': 'application/json' } }
          )
        })
      )

      await expect(yearMetadataService.getMetadata(mockYear)).rejects.toThrow(
        'Data not found while loading'
      )
    })

    it('should throw error for other errors', async () => {
      server.use(
        http.get('*/api/years/2025/metadata', () => {
          return new HttpResponse(JSON.stringify({ error: 'Server Error' }), {
            status: 500,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      await expect(yearMetadataService.getMetadata(mockYear)).rejects.toThrow('Server Error')
    })
  })

  describe('createMetadata', () => {
    it('should create metadata for a specific year', async () => {
      const response: ApiResponse<YearMetadata> = {
        data: mockMetadata,
        message: 'Created',
        success: true,
        timestamp: new Date().toISOString(),
      }

      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.post('*/api/years/2025/metadata', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(response)
        })
      )

      const result = await yearMetadataService.createMetadata(mockYear, mockFormData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/years/2025/metadata')
      expect(capturedBody).toEqual(mockFormData)
      expect(result).toEqual(mockMetadata)
    })

    it('should validate required fields', async () => {
      const invalidData = { highest_ticket_number: 0 } as YearMetadataFormData
      server.use(
        http.post('*/api/years/2025/metadata', () => {
          return new HttpResponse(JSON.stringify({ message: 'Validation failed' }), {
            status: 400,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      await expect(yearMetadataService.createMetadata(mockYear, invalidData)).rejects.toThrow(
        'Validation failed'
      )
    })
  })

  describe('updateMetadata', () => {
    it('should update metadata for a specific year', async () => {
      const updatedMetadata = { ...mockMetadata, highest_ticket_number: 6000 }
      const response: ApiResponse<YearMetadata> = {
        data: updatedMetadata,
        message: 'Updated',
        success: true,
        timestamp: new Date().toISOString(),
      }

      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.put('*/api/years/2025/metadata', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json(response)
        })
      )

      const updatedFormData = { ...mockFormData, highest_ticket_number: 6000 }
      const result = await yearMetadataService.updateMetadata(mockYear, updatedFormData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/years/2025/metadata')
      expect(capturedBody).toEqual(updatedFormData)
      expect(result).toEqual(updatedMetadata)
      expect(result.highest_ticket_number).toBe(6000)
    })
  })

  describe('deleteMetadata', () => {
    it('should delete metadata for a specific year', async () => {
      const response: ApiResponse<null> = {
        data: null,
        message: 'Deleted',
        success: true,
        timestamp: new Date().toISOString(),
      }

      let capturedUrl = ''
      server.use(
        http.delete('*/api/years/2025/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(response)
        })
      )

      await yearMetadataService.deleteMetadata(mockYear)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/years/2025/metadata')
    })
  })

  describe('API URL validation', () => {
    it('should use correct API paths with /api/ prefix', async () => {
      const getResponse: ApiResponse<YearMetadata> = {
        data: mockMetadata,
        message: 'Success',
        success: true,
        timestamp: new Date().toISOString(),
      }
      const postResponse: ApiResponse<YearMetadata> = {
        data: mockMetadata,
        message: 'Created',
        success: true,
        timestamp: new Date().toISOString(),
      }
      const putResponse: ApiResponse<YearMetadata> = {
        data: mockMetadata,
        message: 'Updated',
        success: true,
        timestamp: new Date().toISOString(),
      }
      const deleteResponse: ApiResponse<null> = {
        data: null,
        message: 'Deleted',
        success: true,
        timestamp: new Date().toISOString(),
      }

      let getUrl = ''
      let postUrl = ''
      let putUrl = ''
      let deleteUrl = ''

      server.use(
        http.get('*/api/years/2025/metadata', ({ request }) => {
          getUrl = request.url
          return HttpResponse.json(getResponse)
        }),
        http.post('*/api/years/2025/metadata', ({ request }) => {
          postUrl = request.url
          return HttpResponse.json(postResponse)
        }),
        http.put('*/api/years/2025/metadata', ({ request }) => {
          putUrl = request.url
          return HttpResponse.json(putResponse)
        }),
        http.delete('*/api/years/2025/metadata', ({ request }) => {
          deleteUrl = request.url
          return HttpResponse.json(deleteResponse)
        })
      )

      await yearMetadataService.getMetadata(2025)
      expect(new URL(getUrl).pathname).toBe('/api/years/2025/metadata')

      await yearMetadataService.createMetadata(2025, mockFormData)
      expect(new URL(postUrl).pathname).toBe('/api/years/2025/metadata')

      await yearMetadataService.updateMetadata(2025, mockFormData)
      expect(new URL(putUrl).pathname).toBe('/api/years/2025/metadata')

      await yearMetadataService.deleteMetadata(2025)
      expect(new URL(deleteUrl).pathname).toBe('/api/years/2025/metadata')
    })
  })
})
