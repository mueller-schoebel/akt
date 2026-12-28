import { afterEach, describe, expect, it, vi } from 'vitest'
import { renderHook } from '@testing-library/react'
import { analyticsService } from '@shared/services/analytics'
import { usePageViewTracking } from './usePageViewTracking'

afterEach(() => vi.restoreAllMocks())

describe('usePageViewTracking', () => {
  it('reports a pageview per tab change using the route pattern', () => {
    const view = vi.spyOn(analyticsService, 'trackPageView').mockImplementation(() => undefined)
    const { rerender } = renderHook(({ tab }) => usePageViewTracking(tab, false), {
      initialProps: { tab: 'home' },
    })
    rerender({ tab: 'items' })
    rerender({ tab: 'items' })
    expect(view.mock.calls).toEqual([['/home'], ['/items']])
  })

  it('suppresses tracking for demo organizations before the first pageview', () => {
    const order: string[] = []
    vi.spyOn(analyticsService, 'setSuppressed').mockImplementation((v) => {
      order.push(`suppressed:${v}`)
    })
    vi.spyOn(analyticsService, 'trackPageView').mockImplementation(() => {
      order.push('view')
    })
    renderHook(() => usePageViewTracking('home', true))
    expect(order).toEqual(['suppressed:true', 'view'])
  })
})
