import { describe, it, expect, afterEach } from 'vitest'
import { renderHook, act } from '@testing-library/react'
import { useCoarsePointer } from './useCoarsePointer'

const originalMatchMedia = window.matchMedia

/**
 * Installs a controllable `matchMedia` mock for the coarse-pointer query.
 * @param initial - Initial `matches` value.
 * @returns A setter that flips the match state and notifies listeners.
 */
function mockPointer(initial: boolean) {
  let matches = initial
  const listeners = new Set<() => void>()
  window.matchMedia = ((query: string) => ({
    get matches() {
      return matches
    },
    media: query,
    addEventListener: (_: string, listener: () => void) => listeners.add(listener),
    removeEventListener: (_: string, listener: () => void) => listeners.delete(listener),
  })) as unknown as typeof window.matchMedia
  return (next: boolean) => {
    matches = next
    listeners.forEach((listener) => listener())
  }
}

describe('useCoarsePointer', () => {
  afterEach(() => {
    window.matchMedia = originalMatchMedia
  })

  it('is false for a fine pointer', () => {
    mockPointer(false)
    expect(renderHook(() => useCoarsePointer()).result.current).toBe(false)
  })

  it('is true for a coarse pointer and queries pointer: coarse', () => {
    mockPointer(true)
    expect(renderHook(() => useCoarsePointer()).result.current).toBe(true)
  })

  it('reacts to pointer capability changes', () => {
    const setPointer = mockPointer(false)
    const { result } = renderHook(() => useCoarsePointer())
    act(() => setPointer(true))
    expect(result.current).toBe(true)
    act(() => setPointer(false))
    expect(result.current).toBe(false)
  })

  it('falls back to false when matchMedia is unavailable', () => {
    // @ts-expect-error simulating an environment without matchMedia
    window.matchMedia = undefined
    expect(renderHook(() => useCoarsePointer()).result.current).toBe(false)
  })
})
