import { describe, it, expect, beforeEach } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { eventBus, EVENTS } from '@shared/utils'
import { useYearHasDraw } from './useYearHasDraw'

describe('useYearHasDraw', () => {
  beforeEach(() => {
    server.use(http.get('*/api/draws/*/latest', () => new HttpResponse(null, { status: 404 })))
  })

  it('re-checks draw status when a DRAW_UPDATED event fires for the same year', async () => {
    const { result } = renderHook(() => useYearHasDraw(2026))

    await waitFor(() => expect(result.current.isLoading).toBe(false))
    expect(result.current.hasDraw).toBe(false)

    server.use(
      http.get('*/api/draws/*/latest', () =>
        HttpResponse.json({ id: 1, year: 2026, draw_at: '2026-08-06T00:00:00Z' })
      )
    )
    eventBus.emit(EVENTS.DRAW_UPDATED)

    await waitFor(() => expect(result.current.hasDraw).toBe(true))
  })
})
