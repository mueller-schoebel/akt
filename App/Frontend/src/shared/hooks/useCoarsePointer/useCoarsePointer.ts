import { useSyncExternalStore } from 'react'

/** Media query matching devices whose primary pointer is imprecise (touch). */
export const COARSE_POINTER_QUERY = '(pointer: coarse)'

/**
 * Subscribes to changes of the coarse-pointer media query.
 * @param onChange - Callback invoked when the match state changes.
 * @returns Unsubscribe function.
 */
function subscribe(onChange: () => void): () => void {
  if (typeof window.matchMedia !== 'function') return () => {}
  const query = window.matchMedia(COARSE_POINTER_QUERY)
  query.addEventListener('change', onChange)
  return () => query.removeEventListener('change', onChange)
}

/**
 * Reads the current coarse-pointer state.
 * @returns Whether the primary pointer is coarse.
 */
function getSnapshot(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia(COARSE_POINTER_QUERY).matches
}

/**
 * Detects touch-first devices via the `(pointer: coarse)` media query — deliberately not by
 * screen width, so a narrow desktop window still gets hover tooltips and a large tablet gets
 * tap popovers. Reactive to changes (e.g. docking a tablet to a mouse).
 * @returns True when the primary input is a coarse pointer (touch).
 */
export function useCoarsePointer(): boolean {
  return useSyncExternalStore(subscribe, getSnapshot, () => false)
}
