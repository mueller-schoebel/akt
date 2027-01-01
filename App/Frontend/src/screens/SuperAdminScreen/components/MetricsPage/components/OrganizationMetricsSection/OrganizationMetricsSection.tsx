/**
 * OrganizationMetricsSection Component
 * Usage counts per organization over the last 12 weeks, expandable to single
 * weeks. Read only. The backend already withholds small customer counts and
 * exact login numbers in this response (other Super Admin views show exact
 * figures); this component only displays what it receives.
 */

import { useTranslation } from 'react-i18next'
import { LineChartOutlined } from '@ant-design/icons'
import EntityList from '@components/EntityList/EntityList'
import type { EntityListService } from '@components/EntityList/EntityList.types'
import { metricsService } from '@shared/services/metrics'
import { WeeklyMetricsTable } from './components'
import { useOrganizationMetricsColumns } from './hooks'
import type { OrganizationMetricsRow } from './utils'

/** The endpoint returns every organization at once; search and paging happen here. */
const entityService: EntityListService<OrganizationMetricsRow> = {
  /**
   * Loads every organization, then filters by name and cuts out one page.
   * @param page - Page number, starting at 1.
   * @param perPage - Page size.
   * @param search - Part of the organization's name.
   * @returns The requested page.
   */
  getAll: async (page, perPage, search = '') => {
    const { weeks, min_group_size, organizations } = await metricsService.getOrganizationMetrics()
    const needle = search.trim().toLowerCase()
    const matches = organizations.filter(({ name }) => name.toLowerCase().includes(needle))
    return {
      total: matches.length,
      page,
      per_page: perPage,
      total_pages: Math.ceil(matches.length / perPage),
      organizations: matches
        .slice((page - 1) * perPage, page * perPage)
        .map((row) => ({ ...row, weekStarts: weeks, minGroupSize: min_group_size })),
    }
  },
  /**
   * Never called: the list hides the delete action.
   * @returns A rejected promise.
   */
  delete: () => Promise.reject(new Error('Metrics are read only')),
}

/**
 * Renders the per-organization figures as a read-only list.
 * @returns The section.
 */
export function OrganizationMetricsSection() {
  const { t } = useTranslation('shared')
  const columns = useOrganizationMetricsColumns()

  /**
   * Renders an expanded row's single weeks.
   * @param row - The organization's figures.
   * @returns The week table.
   */
  const renderWeeks = (row: OrganizationMetricsRow) => <WeeklyMetricsTable organization={row} />

  return (
    <EntityList<OrganizationMetricsRow>
      title={t('platform_metrics.organizations.title')}
      entityNameSingular={t('platform_metrics.organizations.singular')}
      entityNamePlural={t('platform_metrics.organizations.plural')}
      description={t('platform_metrics.organizations.description')}
      icon={<LineChartOutlined />}
      service={entityService}
      entitiesKey="organizations"
      // Its own address parameters: OrganizationList is also "organizations"
      urlKey="organization_metrics"
      columns={columns}
      searchPlaceholder={t('platform_metrics.organizations.search_placeholder')}
      hideCreateButton
      hideEditAction
      hideDeleteAction
      expandable={{ expandedRowRender: renderWeeks }}
    />
  )
}
