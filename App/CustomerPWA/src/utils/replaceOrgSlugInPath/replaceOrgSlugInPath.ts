/**
 * Swaps the org slug in a `/kunde/<org_slug>[/rest]` path, keeping
 * whatever route segments follow it — used by the org-switcher so
 * switching orgs stays on the same tab (calendar/meine-preise/konto).
 * @param pathname - The path to rewrite, e.g. `window.location.pathname`.
 * @param newSlug - The org slug to switch to.
 * @returns The rewritten path, or `/kunde/<newSlug>` if `pathname` had no org slug.
 */
export function replaceOrgSlugInPath(pathname: string, newSlug: string): string {
  const match = /^\/kunde\/[^/]+(\/.*)?$/.exec(pathname)
  if (!match) return `/kunde/${newSlug}`
  return `/kunde/${newSlug}${match[1] ?? ''}`
}
