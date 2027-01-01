import { Tabs } from 'antd'
import { useTranslation } from 'react-i18next'
import { useUrlState } from '@shared/hooks'
import { oneOf } from '@shared/utils/urlState'
import { ClamavStatusPanel } from './components/ClamavStatusPanel'
import { MetricsPage } from './components/MetricsPage'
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
 * virus-scanner status/control panel. The metrics page sits in its own tab and
 * only loads its data once that tab is opened.
 * @returns The Super Admin shell.
 */
export function SuperAdminScreen() {
  const { t } = useTranslation('shared')

  const [activeTab, setActiveTab] = useUrlState<string>(
    'platform.tab',
    'overview',
    oneOf('overview', 'metrics')
  )

  const tabItems = [
    {
      key: 'overview',
      label: t('platform_metrics.tab_overview'),
      children: (
        <>
          <PlatformStatsPanel />
          <UsageStatsPanel />
          <ClamavStatusPanel />
          <OrganizationList />
        </>
      ),
    },
    {
      key: 'metrics',
      label: t('platform_metrics.tab_metrics'),
      children: <MetricsPage />,
    },
  ]

  return <Tabs activeKey={activeTab} onChange={setActiveTab} items={tabItems} />
}

export default SuperAdminScreen
