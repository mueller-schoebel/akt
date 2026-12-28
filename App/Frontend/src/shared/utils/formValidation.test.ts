import { describe, it, expect, vi } from 'vitest'
import type { FormInstance } from 'antd'
import { isFormValidationError, scrollToFirstFormError } from './formValidation'

describe('isFormValidationError', () => {
  it('recognizes a Form.validateFields() rejection', () => {
    expect(isFormValidationError({ errorFields: [{ name: ['email'], errors: [] }] })).toBe(true)
  })

  it('rejects errors without an errorFields array', () => {
    expect(isFormValidationError(new Error('network down'))).toBe(false)
    expect(isFormValidationError({ errorFields: 'nope' })).toBe(false)
    expect(isFormValidationError(null)).toBe(false)
  })
})

describe('scrollToFirstFormError', () => {
  it('scrolls to the first invalid field and returns true', () => {
    const scrollToField = vi.fn()
    const form = { scrollToField } as unknown as FormInstance
    const err = { errorFields: [{ name: ['email'], errors: [] }, { name: ['password'], errors: [] }] }

    expect(scrollToFirstFormError(form, err)).toBe(true)
    expect(scrollToField).toHaveBeenCalledWith(['email'], { behavior: 'smooth', block: 'center' })
  })

  it('does nothing and returns false for a non-validation error', () => {
    const scrollToField = vi.fn()
    const form = { scrollToField } as unknown as FormInstance

    expect(scrollToFirstFormError(form, new Error('api down'))).toBe(false)
    expect(scrollToField).not.toHaveBeenCalled()
  })
})
