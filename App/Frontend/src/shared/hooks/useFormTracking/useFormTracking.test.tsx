import { afterEach, describe, expect, it, vi } from 'vitest'
import { renderHook } from '@testing-library/react'
import { analyticsService } from '@shared/services/analytics'
import { useFormTracking } from './useFormTracking'

afterEach(() => vi.restoreAllMocks())

describe('useFormTracking', () => {
  it('reports validation failures with only a bucketed field count', () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    const { result } = renderHook(() => useFormTracking('customers', 'create'))
    result.current.onFinishFailed({
      errorFields: [{ name: ['first_name'], errors: ['Max'] }, { name: ['email'] }],
    })
    expect(track).toHaveBeenCalledWith('form_validation_failed', {
      form: 'customers',
      fields_invalid_bucket: '1-3',
    })
    expect(JSON.stringify(track.mock.calls)).not.toContain('first_name')
  })

  it('reports opened on the closed-to-open transition only', () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    const { rerender } = renderHook(({ open }) => useFormTracking('blocks', 'edit', open), {
      initialProps: { open: false },
    })
    expect(track).not.toHaveBeenCalled()
    rerender({ open: true })
    rerender({ open: true })
    expect(track.mock.calls).toEqual([['form_opened', { form: 'blocks', mode: 'edit' }]])
  })

  it('reports submitted and abandoned with the current mode', () => {
    const track = vi.spyOn(analyticsService, 'trackEvent').mockImplementation(() => undefined)
    const { result } = renderHook(() => useFormTracking('blocks', 'create'))
    result.current.trackSubmitted()
    result.current.trackAbandoned()
    expect(track.mock.calls).toEqual([
      ['form_submitted', { form: 'blocks', mode: 'create' }],
      ['form_abandoned', { form: 'blocks', mode: 'create' }],
    ])
  })
})
