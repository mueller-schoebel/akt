import { useTranslation } from 'react-i18next'
import type { ColumnsType } from 'antd/es/table'
import { METRIC_LABELS, formatSeriesTotal, formatWeek } from '../../utils'
import type { OrganizationMetricsRow } from '../../utils'

/**
 * Builds the overview columns: name, last action, login class and one total per event type.
 * @returns The table columns.
 */
export function useOrganizationMetricsColumns(): ColumnsType<OrganizationMetricsRow> {
  const { t, i18n } = useTranslation('shared')

  return [
    { title: t('platform_metrics.organizations.name'), dataIndex: 'name', key: 'name' },
    {
      title: t('platform_metrics.organizations.last_action'),
      dataIndex: 'last_action_week',
      key: 'last_action_week',
      /**
       * Shows the week of the last action.
       * @param week - Its Monday, or `null` without any action.
       * @returns The localized date or a placeholder.
       */
      render: (week: string | null) =>
        week ? formatWeek(week, i18n.language) : t('platform_metrics.organizations.no_action'),
    },
    {
      title: t('platform_metrics.organizations.logins'),
      dataIndex: 'login_class',
      key: 'login_class',
      align: 'right',
    },
    ...METRIC_LABELS.map(({ eventType, labelKey }) => ({
      title: t(labelKey),
      key: eventType,
      align: 'right' as const,
      /**
       * Shows the event type's total.
       * @param _ - Unused cell value.
       * @param row - The organization's figures.
       * @returns The total, or its lower bound if a week is withheld.
       */
      render: (_: unknown, row: OrganizationMetricsRow) =>
        formatSeriesTotal(row.metrics[eventType], t),
    })),
  ]
}
