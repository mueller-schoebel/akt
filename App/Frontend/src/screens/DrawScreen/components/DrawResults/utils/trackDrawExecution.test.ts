import { afterEach, describe, expect, it, vi } from 'vitest'
import { analyticsService } from '@shared/services/analytics'
import { ApiError } from '@shared/types'
import { trackDrawExecution } from './trackDrawExecution'

afterEach(() => vi.restoreAllMocks())

describe('trackDrawExecution', () => {
  it('reports started and completed and returns the result', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    await expect(trackDrawExecution(true, Promise.resolve('draw'))).resolves.toBe('draw')
    expect(track.mock.calls).toEqual([
      ['draw_started', { is_rerun: true }],
      ['draw_completed', { is_rerun: true }],
    ])
  })

  it('reports only the error code of a failure and rethrows', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    const error = new ApiError('Draw for 2026 exists', '409', undefined, 'draw.already_exists')
    await expect(trackDrawExecution(false, Promise.reject(error))).rejects.toBe(error)
    expect(track).toHaveBeenLastCalledWith('draw_failed', { error_code: 'draw.already_exists' })
    expect(JSON.stringify(track.mock.calls)).not.toContain('2026')
  })

  it('falls back to a generic code for errors without one', async () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    await expect(trackDrawExecution(false, Promise.reject(new Error('boom')))).rejects.toThrow()
    expect(track).toHaveBeenLastCalledWith('draw_failed', { error_code: 'unknown.error' })
  })
})
