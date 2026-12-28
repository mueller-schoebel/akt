/**
 * Year Metadata Feature Tests - Anforderungsbasiert
 *
 * Diese Tests prüfen die fachlichen Anforderungen aus Benutzersicht:
 * - Metadaten können verwaltet werden (Erstellen, Aktualisieren, Löschen)
 * - Zurücksetzen funktioniert und speichert in DB (0,0,0)
 * - Nicht-existierende Metadaten werden ohne Fehler behandelt
 * - Validierung verhindert ungültige Werte
 * - API-URLs haben korrektes /api/ Präfix
 */

import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { yearMetadataService } from '@shared/services/yearMetadata'
import type { YearMetadata, YearMetadataFormData, ApiResponse } from '@shared/types'

describe('Year Metadata Feature Requirements', () => {
  describe('Anforderung: Metadaten können für ein Jahr erstellt werden', () => {
    it('should create metadata with all required fields', async () => {
      const year = 2025
      const formData: YearMetadataFormData = {
        highest_ticket_number: 5000,
        max_double_winners: 3,
        max_triple_winners: 1,
      }

      const expectedResponse: YearMetadata = {
        id: 1,
        year: 2025,
        highest_ticket_number: 5000,
        max_double_winners: 3,
        max_triple_winners: 1,
        created_at: '2025-11-23T18:00:00Z',
        updated_at: '2025-11-23T18:00:00Z',
      }

      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.post('*/api/years/2025/metadata', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json({
            data: expectedResponse,
            success: true,
            message: 'Created',
            timestamp: new Date().toISOString(),
          })
        })
      )

      const result = await yearMetadataService.createMetadata(year, formData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/years/2025/metadata')
      expect(capturedBody).toEqual(formData)
      expect(result).toEqual(expectedResponse)
      expect(result.year).toBe(year)
    })

    it('should use correct API endpoint with /api/ prefix', async () => {
      const year = 2025
      const formData: YearMetadataFormData = {
        highest_ticket_number: 5000,
        max_double_winners: 3,
        max_triple_winners: 1,
      }

      let capturedUrl = ''
      server.use(
        http.post('*/api/years/2025/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json({
            data: {},
            success: true,
            message: 'Created',
            timestamp: new Date().toISOString(),
          })
        })
      )

      await yearMetadataService.createMetadata(year, formData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toMatch(/^\/api\//)
      expect(url.pathname).toBe('/api/years/2025/metadata')
    })
  })

  describe('Anforderung: Zurücksetzen setzt Werte auf 0,0,0 und speichert in DB', () => {
    it('should allow resetting all values to 0', async () => {
      const year = 2025
      const resetData: YearMetadataFormData = {
        highest_ticket_number: 0,
        max_double_winners: 0,
        max_triple_winners: 0,
      }

      const expectedResponse: YearMetadata = {
        id: 1,
        year: 2025,
        highest_ticket_number: 0,
        max_double_winners: 0,
        max_triple_winners: 0,
        created_at: '2025-11-23T18:00:00Z',
        updated_at: '2025-11-23T19:00:00Z',
      }

      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.put('*/api/years/2025/metadata', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json({
            data: expectedResponse,
            success: true,
            message: 'Updated',
            timestamp: new Date().toISOString(),
          })
        })
      )

      const result = await yearMetadataService.updateMetadata(year, resetData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/years/2025/metadata')
      expect(capturedBody).toEqual(resetData)
      expect(result.highest_ticket_number).toBe(0)
      expect(result.max_double_winners).toBe(0)
      expect(result.max_triple_winners).toBe(0)
    })

    it('should accept 0 as valid value for highest_ticket_number', async () => {
      const year = 2025
      const dataWithZero: YearMetadataFormData = {
        highest_ticket_number: 0,
        max_double_winners: 2,
        max_triple_winners: 1,
      }

      const expectedResponse: YearMetadata = {
        id: 1,
        year: 2025,
        highest_ticket_number: 0,
        max_double_winners: 2,
        max_triple_winners: 1,
        created_at: '2025-11-23T18:00:00Z',
        updated_at: '2025-11-23T18:00:00Z',
      }

      server.use(
        http.post('*/api/years/2025/metadata', () => {
          return HttpResponse.json({
            data: expectedResponse,
            success: true,
            message: 'Created',
            timestamp: new Date().toISOString(),
          })
        })
      )

      const result = await yearMetadataService.createMetadata(year, dataWithZero)

      expect(result.highest_ticket_number).toBe(0)
    })
  })

  describe('Anforderung: Nicht-existierende Metadaten führen nicht zu Fehlern', () => {
    it('should return null for non-existent metadata (404) without throwing error', async () => {
      const year = 2099
      server.use(
        http.get('*/api/years/2099/metadata', () => {
          return new HttpResponse(JSON.stringify({ error: 'Not Found' }), {
            status: 404,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      const result = await yearMetadataService.getMetadata(year)

      expect(result).toBeNull()
    })

    it('should treat a 404 with a message-only body as null', async () => {
      const year = 2025
      server.use(
        http.get('*/api/years/2025/metadata', () => {
          return new HttpResponse(JSON.stringify({ message: 'not found' }), {
            status: 404,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      const result = await yearMetadataService.getMetadata(year)

      expect(result).toBeNull()
    })

    it('should treat a 404 whose message says "not found" as null', async () => {
      const year = 2025
      server.use(
        http.get('*/api/years/2025/metadata', () => {
          return new HttpResponse(JSON.stringify({ message: 'Metadata not found for year 2025' }), {
            status: 404,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      const result = await yearMetadataService.getMetadata(year)

      expect(result).toBeNull()
    })
  })

  describe('Anforderung: Metadaten können aktualisiert werden', () => {
    it('should update existing metadata', async () => {
      const year = 2025
      const updateData: YearMetadataFormData = {
        highest_ticket_number: 6000,
        max_double_winners: 4,
        max_triple_winners: 2,
      }

      const expectedResponse: YearMetadata = {
        id: 1,
        year: 2025,
        highest_ticket_number: 6000,
        max_double_winners: 4,
        max_triple_winners: 2,
        created_at: '2025-11-23T18:00:00Z',
        updated_at: '2025-11-23T19:00:00Z',
      }

      let capturedUrl = ''
      let capturedBody: unknown = null
      server.use(
        http.put('*/api/years/2025/metadata', async ({ request }) => {
          capturedUrl = request.url
          capturedBody = await request.json()
          return HttpResponse.json({
            data: expectedResponse,
            success: true,
            message: 'Updated',
            timestamp: new Date().toISOString(),
          })
        })
      )

      const result = await yearMetadataService.updateMetadata(year, updateData)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/years/2025/metadata')
      expect(capturedBody).toEqual(updateData)
      expect(result).toEqual(expectedResponse)
    })

    it('should allow updating from non-zero to zero values', async () => {
      const year = 2025
      const resetData: YearMetadataFormData = {
        highest_ticket_number: 0,
        max_double_winners: 0,
        max_triple_winners: 0,
      }

      const expectedResponse: YearMetadata = {
        id: 1,
        year: 2025,
        highest_ticket_number: 0,
        max_double_winners: 0,
        max_triple_winners: 0,
        created_at: '2025-11-23T18:00:00Z',
        updated_at: '2025-11-23T19:00:00Z',
      }

      server.use(
        http.put('*/api/years/2025/metadata', () => {
          return HttpResponse.json({
            data: expectedResponse,
            success: true,
            message: 'Updated',
            timestamp: new Date().toISOString(),
          })
        })
      )

      const result = await yearMetadataService.updateMetadata(year, resetData)

      expect(result.highest_ticket_number).toBe(0)
    })
  })

  describe('Anforderung: Metadaten können gelöscht werden', () => {
    it('should delete metadata for a year', async () => {
      const year = 2025
      const deleteResponse: ApiResponse<null> = {
        data: null,
        message: 'Deleted',
        success: true,
        timestamp: new Date().toISOString(),
      }

      let capturedUrl = ''
      server.use(
        http.delete('*/api/years/2025/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(deleteResponse)
        })
      )

      await yearMetadataService.deleteMetadata(year)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/years/2025/metadata')
    })

    it('should use correct DELETE endpoint with /api/ prefix', async () => {
      const year = 2025
      const deleteResponse: ApiResponse<null> = {
        data: null,
        message: 'Deleted',
        success: true,
        timestamp: new Date().toISOString(),
      }

      let capturedUrl = ''
      server.use(
        http.delete('*/api/years/2025/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json(deleteResponse)
        })
      )

      await yearMetadataService.deleteMetadata(year)
      const url = new URL(capturedUrl)

      expect(url.pathname).toMatch(/^\/api\//)
    })
  })

  describe('Anforderung: Metadaten für verschiedene Jahre sind unabhängig', () => {
    it('should fetch metadata for different years independently', async () => {
      const metadata2024: YearMetadata = {
        id: 1,
        year: 2024,
        highest_ticket_number: 3000,
        max_double_winners: 2,
        max_triple_winners: 1,
        created_at: '2024-11-23T18:00:00Z',
        updated_at: '2024-11-23T18:00:00Z',
      }

      const metadata2025: YearMetadata = {
        id: 2,
        year: 2025,
        highest_ticket_number: 5000,
        max_double_winners: 4,
        max_triple_winners: 2,
        created_at: '2025-11-23T18:00:00Z',
        updated_at: '2025-11-23T18:00:00Z',
      }

      server.use(
        http.get('*/api/years/2024/metadata', () => {
          return HttpResponse.json({
            data: metadata2024,
            success: true,
            message: 'Retrieved',
            timestamp: new Date().toISOString(),
          })
        }),
        http.get('*/api/years/2025/metadata', () => {
          return HttpResponse.json({
            data: metadata2025,
            success: true,
            message: 'Retrieved',
            timestamp: new Date().toISOString(),
          })
        })
      )

      const result2024 = await yearMetadataService.getMetadata(2024)
      const result2025 = await yearMetadataService.getMetadata(2025)

      expect(result2024?.year).toBe(2024)
      expect(result2024?.highest_ticket_number).toBe(3000)
      expect(result2025?.year).toBe(2025)
      expect(result2025?.highest_ticket_number).toBe(5000)
    })
  })

  describe('Anforderung: Validierung verhindert ungültige Werte', () => {
    it('should reject negative highest_ticket_number', async () => {
      const year = 2025
      const invalidData: YearMetadataFormData = {
        highest_ticket_number: -1,
        max_double_winners: 3,
        max_triple_winners: 1,
      }

      server.use(
        http.post('*/api/years/2025/metadata', () => {
          return new HttpResponse(JSON.stringify({ message: 'Input payload validation failed' }), {
            status: 400,
            headers: { 'Content-Type': 'application/json' },
          })
        })
      )

      await expect(yearMetadataService.createMetadata(year, invalidData)).rejects.toThrow(
        'Input payload validation failed'
      )
    })

    it('should reject negative max_double_winners', async () => {
      const year = 2025
      const invalidData: YearMetadataFormData = {
        highest_ticket_number: 5000,
        max_double_winners: -1,
        max_triple_winners: 1,
      }

      server.use(
        http.post('*/api/years/2025/metadata', () => {
          return new HttpResponse(null, { status: 400 })
        })
      )

      await expect(yearMetadataService.createMetadata(year, invalidData)).rejects.toThrow()
    })

    it('should reject negative max_triple_winners', async () => {
      const year = 2025
      const invalidData: YearMetadataFormData = {
        highest_ticket_number: 5000,
        max_double_winners: 3,
        max_triple_winners: -1,
      }

      server.use(
        http.post('*/api/years/2025/metadata', () => {
          return new HttpResponse(null, { status: 400 })
        })
      )

      await expect(yearMetadataService.createMetadata(year, invalidData)).rejects.toThrow()
    })
  })

  describe('Anforderung: API-URLs haben /api/ Präfix (KRITISCH)', () => {
    it('should use /api/ prefix for GET endpoint', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/years/2025/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json({
            data: {},
            success: true,
            message: 'Retrieved',
            timestamp: new Date().toISOString(),
          })
        })
      )

      await yearMetadataService.getMetadata(2025)
      const url = new URL(capturedUrl)

      expect(url.pathname).toMatch(/^\/api\//)
      expect(url.pathname).toBe('/api/years/2025/metadata')
    })

    it('should use /api/ prefix for POST endpoint', async () => {
      let capturedUrl = ''
      server.use(
        http.post('*/api/years/2025/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json({
            data: {},
            success: true,
            message: 'Created',
            timestamp: new Date().toISOString(),
          })
        })
      )

      await yearMetadataService.createMetadata(2025, {
        highest_ticket_number: 5000,
        max_double_winners: 3,
        max_triple_winners: 1,
      })
      const url = new URL(capturedUrl)

      expect(url.pathname).toMatch(/^\/api\//)
    })

    it('should use /api/ prefix for PUT endpoint', async () => {
      let capturedUrl = ''
      server.use(
        http.put('*/api/years/2025/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json({
            data: {},
            success: true,
            message: 'Updated',
            timestamp: new Date().toISOString(),
          })
        })
      )

      await yearMetadataService.updateMetadata(2025, {
        highest_ticket_number: 6000,
        max_double_winners: 4,
        max_triple_winners: 2,
      })
      const url = new URL(capturedUrl)

      expect(url.pathname).toMatch(/^\/api\//)
    })

    it('should use /api/ prefix for DELETE endpoint', async () => {
      let capturedUrl = ''
      server.use(
        http.delete('*/api/years/2025/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json({
            data: undefined,
            success: true,
            message: 'Deleted',
            timestamp: new Date().toISOString(),
          })
        })
      )

      await yearMetadataService.deleteMetadata(2025)
      const url = new URL(capturedUrl)

      expect(url.pathname).toMatch(/^\/api\//)
    })

    it('should construct correct URL with year parameter', async () => {
      let capturedUrl = ''
      server.use(
        http.get('*/api/years/2030/metadata', ({ request }) => {
          capturedUrl = request.url
          return HttpResponse.json({
            data: {},
            success: true,
            message: 'Retrieved',
            timestamp: new Date().toISOString(),
          })
        })
      )

      await yearMetadataService.getMetadata(2030)
      const url = new URL(capturedUrl)

      expect(url.pathname).toBe('/api/years/2030/metadata')
    })
  })

  describe('Anforderung: Fehlerbehandlung für echte Server-Fehler', () => {
    it('should throw error for 500 Internal Server Error', async () => {
      const year = 2025
      server.use(
        http.get('*/api/years/2025/metadata', () => {
          return new HttpResponse(null, { status: 500 })
        })
      )

      await expect(yearMetadataService.getMetadata(year)).rejects.toThrow(
        'Request failed with status code 500'
      )
    })

    it('should throw error for network failures', async () => {
      const year = 2025
      server.use(
        http.get('*/api/years/2025/metadata', () => {
          return HttpResponse.error()
        })
      )

      await expect(yearMetadataService.getMetadata(year)).rejects.toThrow('Network Error')
    })

    it('should throw error for 401 Unauthorized', async () => {
      const year = 2025
      server.use(
        http.get('*/api/years/2025/metadata', () => {
          return new HttpResponse(null, { status: 401 })
        })
      )

      await expect(yearMetadataService.getMetadata(year)).rejects.toThrow(
        'Request failed with status code 401'
      )
    })
  })
})
