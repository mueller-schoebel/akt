import { act, renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { useSubmitLock } from './useSubmitLock'

describe('useSubmitLock', () => {
  it('drops calls while the handler is running', async () => {
    let finish = () => {}
    const submit = vi.fn(() => new Promise<void>((resolve) => (finish = resolve)))
    const { result } = renderHook(() => useSubmitLock(submit))

    let first: Promise<void>
    act(() => {
      first = result.current[0]()
      void result.current[0]()
    })
    expect(submit).toHaveBeenCalledTimes(1)
    expect(result.current[1]).toBe(true)

    await act(async () => {
      finish()
      await first
    })
    expect(result.current[1]).toBe(false)
  })

  it('unlocks after a failure', async () => {
    const submit = vi.fn(() => Promise.reject(new Error('failed')))
    const { result } = renderHook(() => useSubmitLock(submit))

    await act(() => expect(result.current[0]()).rejects.toThrow('failed'))
    await act(() => expect(result.current[0]()).rejects.toThrow('failed'))

    expect(submit).toHaveBeenCalledTimes(2)
  })
})
