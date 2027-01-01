import { describe, expect, it } from 'vitest'
import { clearUrlParams, readUrlParam, writeUrlParam } from './urlState'

describe('urlState', () => {
  it('writes, reads and removes one param and keeps the others and the hash', () => {
    window.history.replaceState({}, '', '/?a=1#top')

    writeUrlParam('items.page', '2')
    expect(readUrlParam('items.page')).toBe('2')
    expect(window.location.search).toBe('?a=1&items.page=2')

    writeUrlParam('items.page', null)
    expect(window.location.search).toBe('?a=1')
    expect(window.location.hash).toBe('#top')
  })

  it('does not add history entries', () => {
    const length = window.history.length
    writeUrlParam('view', 'items')
    expect(window.history.length).toBe(length)
  })

  it('clears every param', () => {
    window.history.replaceState({}, '', '/?view=items&items.page=2')
    clearUrlParams()
    expect(window.location.search).toBe('')
  })
})
