/**
 * Extracts the organization slug from a `/kunde/<org_slug>` style path.
 * @param pathname - The path to parse, e.g. `window.location.pathname`.
 * @returns The org slug, or `null` if the path doesn't match.
 */
export function getOrgSlugFromPath(pathname: string): string | null {
  const match = /\/kunde\/([^/]+)/.exec(pathname)
  return match ? match[1] : null
}
