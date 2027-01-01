import { useEffect, useState } from 'react'
import type { Dispatch, SetStateAction } from 'react'
import { readUrlParam, writeUrlParam } from '@shared/utils/urlState'

/** Options of `useUrlState`. */
export interface UseUrlStateOptions {
  /** Keep the value out of the address although it is not the default. */
  hidden?: boolean
}

/**
 * `useState` mirrored in one query parameter (#181). The initial value comes from the
 * address; the default value is left out of it.
 * @param key - Parameter name, or `null` for plain component state.
 * @param fallback - Default value, also used for a missing or invalid parameter.
 * @param parse - Validates the raw parameter; returns `null` to reject it.
 * @param options - Hook options.
 * @returns The value and its setter.
 */
export function useUrlState<T extends string | number>(
  key: string | null,
  fallback: T,
  parse: (raw: string) => T | null,
  options: UseUrlStateOptions = {}
): [T, Dispatch<SetStateAction<T>>] {
  const [value, setValue] = useState<T>(() => {
    const raw = key === null ? null : readUrlParam(key)
    return raw === null ? fallback : (parse(raw) ?? fallback)
  })
  const hidden = !!options.hidden

  useEffect(() => {
    if (key === null) return
    writeUrlParam(key, hidden || value === fallback ? null : String(value))
  }, [key, value, fallback, hidden])

  return [value, setValue]
}
