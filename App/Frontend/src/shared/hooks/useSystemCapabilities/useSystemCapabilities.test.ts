import { describe, it, expect } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { useSystemCapabilities } from './useSystemCapabilities'

describe('useSystemCapabilities', () => {
  it('stays true while the request is pending, then reflects the response', async () => {
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    server.use(
      http.get('*/api/system/capabilities', async () => {
        await gate
        return HttpResponse.json({ logo_upload: false })
      })
    )

    const { result } = renderHook(() => useSystemCapabilities())
    expect(result.current.logoUploadAvailable).toBe(true)
    await new Promise((r) => setTimeout(r, 20))
    expect(result.current.logoUploadAvailable).toBe(true)

    release()
    await waitFor(() => expect(result.current.logoUploadAvailable).toBe(false))
  })

  it('reflects logo_upload=false from the API', async () => {
    server.use(
      http.get('*/api/system/capabilities', () => HttpResponse.json({ logo_upload: false }))
    )
    const { result } = renderHook(() => useSystemCapabilities())
    await waitFor(() => expect(result.current.logoUploadAvailable).toBe(false))
  })

  it('stays true when the request fails (backend stays authoritative)', async () => {
    let called = false
    server.use(
      http.get('*/api/system/capabilities', () => {
        called = true
        return HttpResponse.json({}, { status: 500 })
      })
    )
    const { result } = renderHook(() => useSystemCapabilities())
    await waitFor(() => expect(called).toBe(true))
    // Let the rejected request settle through the hook's catch.
    await new Promise((r) => setTimeout(r, 50))
    expect(result.current.logoUploadAvailable).toBe(true)
  })
})
