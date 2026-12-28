/**
 * useWatchedNumbers hook tests.
 */

import { describe, it, expect, beforeEach } from 'vitest'
import { renderHook, act } from '@testing-library/react'
import { useWatchedNumbers } from './useWatchedNumbers'

describe('useWatchedNumbers', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('starts empty when nothing is stored', () => {
    const { result } = renderHook(() => useWatchedNumbers('test-org', 2026))

    expect(result.current.watchedNumbers).toEqual([])
  })

  it('adds a number and persists it to localStorage', () => {
    const { result } = renderHook(() => useWatchedNumbers('test-org', 2026))

    act(() => result.current.addNumber(42))

    expect(result.current.watchedNumbers).toEqual([42])
    expect(
      JSON.parse(localStorage.getItem('customer-pwa:watched-numbers:test-org:2026')!)
    ).toEqual([42])
  })

  it('deduplicates when the same number is added twice', () => {
    const { result } = renderHook(() => useWatchedNumbers('test-org', 2026))

    act(() => {
      result.current.addNumber(42)
      result.current.addNumber(42)
    })

    expect(result.current.watchedNumbers).toEqual([42])
  })

  it('ignores non-positive-integer input', () => {
    const { result } = renderHook(() => useWatchedNumbers('test-org', 2026))

    act(() => {
      result.current.addNumber(-1)
      result.current.addNumber(0)
      result.current.addNumber(1.5)
    })

    expect(result.current.watchedNumbers).toEqual([])
  })

  it('removes a watched number', () => {
    const { result } = renderHook(() => useWatchedNumbers('test-org', 2026))

    act(() => result.current.addNumber(42))
    act(() => result.current.removeNumber(42))

    expect(result.current.watchedNumbers).toEqual([])
  })

  it('scopes storage per org slug', () => {
    const orgA = renderHook(() => useWatchedNumbers('org-a', 2026))
    const orgB = renderHook(() => useWatchedNumbers('org-b', 2026))

    act(() => orgA.result.current.addNumber(1))
    act(() => orgB.result.current.addNumber(2))

    expect(orgA.result.current.watchedNumbers).toEqual([1])
    expect(orgB.result.current.watchedNumbers).toEqual([2])
  })

  it('loads pre-existing localStorage data on mount', () => {
    localStorage.setItem('customer-pwa:watched-numbers:test-org:2026', JSON.stringify([7, 8]))

    const { result } = renderHook(() => useWatchedNumbers('test-org', 2026))

    expect(result.current.watchedNumbers).toEqual([7, 8])
  })

  it('re-reads from storage when the year changes, instead of keeping the first year in memory', () => {
    const { result, rerender } = renderHook(({ orgSlug, year }) => useWatchedNumbers(orgSlug, year), {
      initialProps: { orgSlug: 'test-org', year: 2026 },
    })

    act(() => result.current.addNumber(42))
    expect(result.current.watchedNumbers).toEqual([42])

    rerender({ orgSlug: 'test-org', year: 2025 })

    expect(result.current.watchedNumbers).toEqual([])
  })

  it('never writes the previous year\'s list under the new year\'s storage key', () => {
    localStorage.setItem('customer-pwa:watched-numbers:test-org:2025', JSON.stringify([9]))

    const { result, rerender } = renderHook(({ orgSlug, year }) => useWatchedNumbers(orgSlug, year), {
      initialProps: { orgSlug: 'test-org', year: 2026 },
    })

    act(() => result.current.addNumber(42))
    rerender({ orgSlug: 'test-org', year: 2025 })

    expect(
      JSON.parse(localStorage.getItem('customer-pwa:watched-numbers:test-org:2025')!)
    ).toEqual([9])
  })
})
