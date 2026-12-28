import { describe, it, expect } from 'vitest'
import { normalizeGrantKeys } from './normalizeGrantKeys'

describe('normalizeGrantKeys', () => {
  it('adds read when write is ticked', () => {
    expect(normalizeGrantKeys(['items:write'], []).sort()).toEqual(['items:read', 'items:write'])
  })

  it('removes write when read is unticked', () => {
    expect(normalizeGrantKeys(['items:write'], ['items:read', 'items:write'])).toEqual([])
  })

  it('keeps read when only write is unticked', () => {
    expect(normalizeGrantKeys(['items:read'], ['items:read', 'items:write'])).toEqual([
      'items:read',
    ])
  })

  it('leaves unrelated features alone', () => {
    expect(normalizeGrantKeys(['donors:read', 'items:read'], ['donors:read']).sort()).toEqual([
      'donors:read',
      'items:read',
    ])
  })
})
