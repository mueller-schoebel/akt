import { ClamavStatusPanel } from './components/ClamavStatusPanel'
import { OrganizationList } from './components/OrganizationList'
import { PlatformStatsPanel } from './components/PlatformStatsPanel'
import { UsageStatsPanel } from './components/UsageStatsPanel'

/**
 * Super Admin shell — the entirely separate app entered by a SuperAdminPrincipal.
 *
 * Unlike the org-scoped tab layout (Items/Customers/Draw/...), this shell has
 * no meaning for org-scoped entities: a Super Admin manages Organizations
 * themselves, not the data inside one. Renders platform-wide stat tiles
 * (HAP-30) and feature-usage stat tiles (AT-154) above the organization
 * list (create/soft-delete/restore, stats columns), plus the ClamAV
 * virus-scanner status/control panel.
 * @returns The Super Admin shell.
 */
export function SuperAdminScreen() {
  return (
    <>
      <PlatformStatsPanel />
      <UsageStatsPanel />
      <ClamavStatusPanel />
      <OrganizationList />
    </>
  )
}

export default SuperAdminScreen
