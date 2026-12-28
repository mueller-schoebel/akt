import { describe, it, expect, beforeEach } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { eventBus, EVENTS } from '@shared/utils'
import { useYearMetadataStatus } from './useYearMetadataStatus'

describe('useYearMetadataStatus', () => {
  beforeEach(() => {
    server.use(http.get('*/api/years/*/metadata', () => new HttpResponse(null, { status: 404 })))
  })

  it('reports metadataExists false until metadata is created', async () => {
    const { result } = renderHook(() => useYearMetadataStatus(2026))

    await waitFor(() => expect(result.current.isLoading).toBe(false))
    expect(result.current.metadataExists).toBe(false)
  })

  it('re-checks metadata status when a YEAR_METADATA_UPDATED event fires', async () => {
    const { result } = renderHook(() => useYearMetadataStatus(2026))

    await waitFor(() => expect(result.current.isLoading).toBe(false))
    expect(result.current.metadataExists).toBe(false)

    server.use(
      http.get('*/api/years/*/metadata', () =>
        HttpResponse.json({
          id: 1,
          year: 2026,
          highest_ticket_number: 100,
          max_double_winners: 0,
          max_triple_winners: 0,
          created_at: '2026-08-06T00:00:00Z',
          updated_at: '2026-08-06T00:00:00Z',
        })
      )
    )
    eventBus.emit(EVENTS.YEAR_METADATA_UPDATED)

    await waitFor(() => expect(result.current.metadataExists).toBe(true))
  })
})
