import { act, renderHook, waitFor } from '@testing-library/react'
import type { MessageInstance } from 'antd/es/message/interface'
import { describe, expect, it, vi } from 'vitest'
import { usePlatformToggle } from './usePlatformToggle'

const messages = {
  loadError: 'load failed',
  toggleError: 'toggle failed',
  enabledSuccess: 'now on',
  disabledSuccess: 'now off',
}

function setup({
  initial = false,
  load = vi.fn<() => Promise<boolean>>().mockResolvedValue(initial),
  save = vi.fn<(checked: boolean) => Promise<boolean>>((checked) => Promise.resolve(checked)),
} = {}) {
  const success = vi.fn()
  const error = vi.fn()
  const message = { success, error } as unknown as MessageInstance
  const view = renderHook(() => usePlatformToggle({ message, initial, load, save, messages }))
  return { ...view, load, save, success, error }
}

describe('usePlatformToggle', () => {
  it('starts with the initial value and takes the loaded one', async () => {
    const { result, load } = setup({ load: vi.fn().mockResolvedValue(true) })
    expect(result.current.enabled).toBe(false)
    await waitFor(() => expect(result.current.enabled).toBe(true))
    expect(load).toHaveBeenCalledTimes(1)
  })

  it('keeps the initial value and reports a load error', async () => {
    const load = vi.fn().mockRejectedValue(new Error('boom'))
    const { result, error } = setup({ initial: true, load })
    await waitFor(() => expect(error).toHaveBeenCalledWith('load failed'))
    expect(result.current.enabled).toBe(true)
  })

  it.each([
    [false, true, 'now on'],
    [true, false, 'now off'],
  ])('switches from %s to %s and reports it', async (initial, checked, text) => {
    const { result, save, success, load } = setup({ initial })
    await waitFor(() => expect(load).toHaveBeenCalled())
    await act(() => result.current.toggle(checked))
    expect(save).toHaveBeenCalledWith(checked)
    expect(result.current.enabled).toBe(checked)
    expect(result.current.loading).toBe(false)
    expect(success).toHaveBeenCalledWith(text)
  })

  it('takes the value the server returns', async () => {
    const { result, load } = setup({ save: vi.fn().mockResolvedValue(false) })
    await waitFor(() => expect(load).toHaveBeenCalled())
    await act(() => result.current.toggle(true))
    expect(result.current.enabled).toBe(false)
  })

  it('reverts and reports a failed update', async () => {
    const save = vi.fn().mockRejectedValue(new Error('boom'))
    const { result, load, error } = setup({ save })
    await waitFor(() => expect(load).toHaveBeenCalled())
    await act(() => result.current.toggle(true))
    expect(result.current.enabled).toBe(false)
    expect(result.current.loading).toBe(false)
    expect(error).toHaveBeenCalledWith('toggle failed')
  })
})
