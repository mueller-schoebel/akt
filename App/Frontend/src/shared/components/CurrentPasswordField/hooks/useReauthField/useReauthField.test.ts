import { describe, expect, it, vi } from 'vitest'
import { act, renderHook } from '@testing-library/react'
import type { FormInstance } from 'antd'
import { ApiError } from '@shared/types'
import { useReauthField } from './useReauthField'

const fakeForm = () => ({ setFieldValue: vi.fn() }) as unknown as FormInstance

describe('useReauthField', () => {
  it('forces the field on auth.reauth_required and resets when the modal closes', () => {
    const form = fakeForm()
    const { result, rerender } = renderHook(({ open }) => useReauthField(form, open), {
      initialProps: { open: true },
    })

    act(() => result.current.handleReauthError(new ApiError('x', '400', {}, 'auth.reauth_required')))
    expect(result.current.forced).toBe(true)

    rerender({ open: false })
    expect(result.current.forced).toBe(false)
  })

  it('clears current_password on auth.reauth_invalid', () => {
    const form = fakeForm()
    const { result } = renderHook(() => useReauthField(form, true))

    act(() => result.current.handleReauthError(new ApiError('x', '403', {}, 'auth.reauth_invalid')))

    expect(form.setFieldValue).toHaveBeenCalledWith('current_password', '')
    expect(result.current.forced).toBe(false)
  })

  it('ignores other errors', () => {
    const form = fakeForm()
    const { result } = renderHook(() => useReauthField(form, true))

    act(() => result.current.handleReauthError(new Error('validation')))
    act(() => result.current.handleReauthError(new ApiError('x', '429', {})))

    expect(form.setFieldValue).not.toHaveBeenCalled()
    expect(result.current.forced).toBe(false)
  })
})
