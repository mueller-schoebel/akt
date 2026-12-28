import { describe, it, expect } from 'vitest'
import { http, HttpResponse } from 'msw'
import { server } from '@/tests/mswServer'
import { systemHealthService } from './systemHealthService'

describe('systemHealthService', () => {
  it('getCapabilities returns the payload', async () => {
    server.use(
      http.get('*/api/system/capabilities', () => HttpResponse.json({ logo_upload: false }))
    )
    expect(await systemHealthService.getCapabilities()).toEqual({ logo_upload: false })
  })

  it('getClamavStatus returns state and reason', async () => {
    server.use(
      http.get('*/api/platform/clamav', () =>
        HttpResponse.json({ state: 'down', reason: 'container_stopped' })
      )
    )
    expect(await systemHealthService.getClamavStatus()).toEqual({
      state: 'down',
      reason: 'container_stopped',
    })
  })

  it('startClamav and restartClamav POST to their endpoints', async () => {
    server.use(
      http.post('*/api/platform/clamav/start', () =>
        HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
      ),
      http.post('*/api/platform/clamav/restart', () =>
        HttpResponse.json({ state: 'starting', reason: null }, { status: 202 })
      )
    )
    expect((await systemHealthService.startClamav()).state).toBe('starting')
    expect((await systemHealthService.restartClamav()).state).toBe('starting')
  })
})
