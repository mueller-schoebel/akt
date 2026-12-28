import { describe, it, expect } from 'vitest'
import { unwrapApiResponse } from './unwrapApiResponse'

describe('unwrapApiResponse', () => {
  it('extracts data from an ApiResponse envelope', () => {
    const envelope = { data: { id: 1, name: 'Acme' }, success: true }
    expect(unwrapApiResponse<{ id: number; name: string }>(envelope)).toEqual({
      id: 1,
      name: 'Acme',
    })
  })

  it('returns the response unchanged when it is not an envelope', () => {
    const plain = { id: 1, name: 'Acme' }
    expect(unwrapApiResponse<{ id: number; name: string }>(plain)).toBe(plain)
  })

  it('returns an array response unchanged', () => {
    const list = [{ id: 1 }, { id: 2 }]
    expect(unwrapApiResponse<{ id: number }[]>(list)).toBe(list)
  })

  it('handles undefined and null responses', () => {
    expect(unwrapApiResponse<undefined>(undefined)).toBeUndefined()
    expect(unwrapApiResponse<null>(null)).toBeNull()
  })
})
