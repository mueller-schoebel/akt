import { afterEach, describe, expect, it, vi } from 'vitest'
import { analyticsService } from '@shared/services/analytics'
import { ApiError } from '@shared/types'
import { createApiErrorTracker, toStatusClass } from './apiErrorTracking'
import { translateApiError } from './errorMessages'

afterEach(() => vi.restoreAllMocks())

const apiError = (status: string, errorCode?: string) =>
  new ApiError('Item "Secret Prize" for max@example.org failed', status, { id: 42 }, errorCode)

describe('toStatusClass', () => {
  it.each([
    ['400', '400'],
    ['401', '401'],
    ['403', '403'],
    ['404', '404'],
    ['409', '409'],
    ['422', '422'],
    ['429', '429'],
    ['418', '4xx'],
    ['500', '5xx'],
    ['503', '5xx'],
    ['UNKNOWN', 'network'],
    ['302', 'network'],
  ])('maps status %s to %s', (status, expected) => {
    expect(toStatusClass(status)).toBe(expected)
  })
})

describe('createApiErrorTracker', () => {
  it('emits api_error with only error_code and status_class', () => {
    const track = vi.fn()
    createApiErrorTracker(track)(apiError('409', 'user.username_exists'))
    expect(track).toHaveBeenCalledOnce()
    const [name, props] = track.mock.calls[0]
    expect(name).toBe('api_error')
    expect(props).toEqual({ error_code: 'user.username_exists', status_class: '409' })
    expect(Object.keys(props).sort()).toEqual(['error_code', 'status_class'])
    expect(JSON.stringify(track.mock.calls)).not.toMatch(/Secret|example|42/)
  })

  it('reports a generic code for errors without a usable error_code', () => {
    const track = vi.fn()
    const trackError = createApiErrorTracker(track)
    trackError(apiError('500'))
    trackError(apiError('UNKNOWN', 'not a code'))
    expect(track.mock.calls).toEqual([
      ['api_error', { error_code: 'unknown.error', status_class: '5xx' }],
      ['api_error', { error_code: 'unknown.error', status_class: 'network' }],
    ])
  })

  it('ignores non-ApiError values', () => {
    const track = vi.fn()
    createApiErrorTracker(track)(new Error('boom'))
    expect(track).not.toHaveBeenCalled()
  })

  it('counts the same error instance only once', () => {
    const track = vi.fn()
    const trackError = createApiErrorTracker(track, () => 0)
    const error = apiError('404', 'item.not_found')
    trackError(error)
    trackError(error)
    expect(track).toHaveBeenCalledOnce()
  })

  it('dedupes an identical code and status within the window, then counts again', () => {
    const track = vi.fn()
    let now = 1000
    const trackError = createApiErrorTracker(track, () => now)
    trackError(apiError('409', 'item.exists'))
    now += 4_999
    trackError(apiError('409', 'item.exists'))
    expect(track).toHaveBeenCalledOnce()
    trackError(apiError('400', 'item.exists'))
    trackError(apiError('409', 'item.other'))
    expect(track).toHaveBeenCalledTimes(3)
    now += 5_001
    trackError(apiError('409', 'item.exists'))
    expect(track).toHaveBeenCalledTimes(4)
  })

  it('never throws when the tracker fails', () => {
    const trackError = createApiErrorTracker(() => {
      throw new Error('tracker down')
    })
    expect(() => trackError(apiError('500', 'x.y'))).not.toThrow()
  })
})

describe('translateApiError tracking', () => {
  it('tracks through the analytics service and keeps its return value', () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    const error = apiError('403', 'tracking.test_forbidden')
    expect(translateApiError(error, 'fallback')).toBe(translateApiError(error, 'fallback'))
    expect(translateApiError(apiError('418', 'tracking.test_teapot'), 'fallback')).toBe('fallback')
    expect(track).toHaveBeenCalledWith('api_error', {
      error_code: 'tracking.test_forbidden',
      status_class: '403',
    })
    expect(track).toHaveBeenCalledTimes(2)
  })

  it('still returns the fallback when tracking throws', () => {
    vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => {
      throw new Error('tracker down')
    })
    expect(translateApiError(apiError('418', 'tracking.test_throw'), 'fallback')).toBe('fallback')
  })

  it('does not track non-API errors', () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    expect(translateApiError(new Error('x'), 'fallback')).toBe('fallback')
    expect(track).not.toHaveBeenCalled()
  })

  it('is a no-op towards the network while the analytics flag is off', () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch')
    translateApiError(apiError('500', 'tracking.test_flag_off'), 'fallback')
    expect(fetchSpy).not.toHaveBeenCalled()
    expect(document.querySelector('script[data-website-id]')).toBeNull()
  })
})
