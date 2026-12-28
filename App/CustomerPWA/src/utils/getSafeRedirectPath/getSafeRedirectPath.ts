/**
 * Validates a `redirect` query param before handing it to `navigate()`.
 *
 * Only a same-origin, path-relative target is allowed — a single leading
 * `/` not followed by another `/` or `\` (which browsers also treat as a
 * protocol-relative or scheme-carrying prefix). Anything else (an absolute
 * URL, `//evil.com`, `/\evil.com`) falls back to `fallbackPath`.
 * @param redirectParam - The raw `redirect` query param value, or `null`.
 * @param fallbackPath - The path to use when `redirectParam` is missing or unsafe.
 * @returns A path safe to pass to `navigate()`.
 */
export function getSafeRedirectPath(redirectParam: string | null, fallbackPath: string): string {
  if (redirectParam && /^\/(?!\/|\\)/.test(redirectParam)) {
    return redirectParam
  }
  return fallbackPath
}
