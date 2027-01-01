/**
 * View state in the query string, so that a copied address opens the same view (#181).
 * Only enums, numbers and IDs belong here: the query string ends up in browser history,
 * chat tools and server logs, so never write personal data into it.
 */

/**
 * Reads one query parameter of the current address.
 * @param key - Parameter name.
 * @returns The value, or `null` if the parameter is missing.
 */
export function readUrlParam(key: string): string | null {
  return new URLSearchParams(window.location.search).get(key)
}

/**
 * Replaces the current history entry's query string.
 * @param params - The new parameters.
 */
function replaceSearch(params: URLSearchParams): void {
  const search = params.toString()
  const { pathname, hash } = window.location
  window.history.replaceState(
    window.history.state,
    '',
    `${pathname}${search ? `?${search}` : ''}${hash}`
  )
}

/**
 * Sets or removes one query parameter without adding a history entry.
 * @param key - Parameter name.
 * @param value - New value, or `null` to remove the parameter.
 */
export function writeUrlParam(key: string, value: string | null): void {
  const params = new URLSearchParams(window.location.search)
  if (value === null) params.delete(key)
  else params.set(key, value)
  replaceSearch(params)
}

/** Removes every query parameter, e.g. on sign-out. */
export function clearUrlParams(): void {
  replaceSearch(new URLSearchParams())
}

/**
 * Builds a parser for `useUrlState` that only accepts the listed values.
 * @param values - Allowed values.
 * @returns A function returning the matching value, or `null`.
 */
export function oneOf<T extends string>(...values: T[]): (raw: string) => T | null {
  return (raw) => values.find((value) => value === raw) ?? null
}
