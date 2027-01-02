/**
 * OrganizationMobileCard
 * Builds the compact/expanded card content for a single organization, used by
 * OrganizationList's `renderMobileCard` prop on mobile viewports.
 */

import { Space, Switch, Tag, Typography } from 'antd'
import { BankOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import type { EntityCardRenderResult } from '@components/EntityList/EntityCardList'
import type { Organization } from '@shared/types'
import { formatCurrency } from '@shared/utils'
import { XlsxImportOverrideSelect } from '../XlsxImportOverrideSelect'
import { HelpTooltip } from '@components/HelpTooltip'

const { Text } = Typography

/**
 * Handlers and state needed to render an organization's mobile card.
 */
export interface OrganizationMobileCardContext {
  t: TFunction
  onTogglePwaEnabled: (record: Organization, checked: boolean) => void
  togglingPwaEnabledId: string | null
  onXlsxImportSaved: () => void
}

/**
 * Builds the compact and expanded card content for an organization record.
 * @param record - The organization to render.
 * @param context - Translation function and PWA and Excel-import wiring.
 * @returns Compact (name, slug, status) and expanded (stats, PWA and Excel-import switches) JSX.
 */
export function renderOrganizationMobileCard(
  record: Organization,
  context: OrganizationMobileCardContext
): EntityCardRenderResult {
  const { t, onTogglePwaEnabled, togglingPwaEnabledId, onXlsxImportSaved } = context
  const stats = record.stats
  const rows: Array<[string, string | number]> = [
    [t('organizations.columns.user_count'), stats?.user_count ?? 0],
    [t('organizations.columns.item_count'), stats?.item_count ?? 0],
    [t('organizations.columns.donor_count'), stats?.donor_count ?? 0],
    [t('organizations.columns.customer_count'), stats?.customer_count ?? 0],
    [
      t('organizations.columns.total_item_value'),
      formatCurrency(stats?.total_item_value, record.currency),
    ],
    [
      t('organizations.columns.years'),
      stats?.years && stats.years.length > 0 ? stats.years.join(', ') : '-',
    ],
  ]

  return {
    compact: (
      <Space align="start">
        <BankOutlined />
        <div>
          <div>
            <Text strong>{record.name}</Text>
            {record.is_demo && (
              <Tag color="purple" style={{ marginInlineStart: 8 }}>
                {t('organizations.demo_badge')}
              </Tag>
            )}
          </div>
          <Space size="small">
            <Text type="secondary" style={{ fontSize: '0.85em' }}>
              {record.slug}
            </Text>
            <Tag color={record.deleted_at === null ? 'success' : 'default'}>
              {record.deleted_at === null
                ? t('organizations.status.active')
                : t('organizations.status.deleted')}
            </Tag>
          </Space>
        </div>
      </Space>
    ),
    expanded: (
      <Space orientation="vertical" size="small" style={{ width: '100%' }}>
        {rows.map(([label, value]) => (
          <div key={label} style={{ display: 'flex', justifyContent: 'space-between' }}>
            <Text type="secondary">{label}</Text>
            <Text>{value}</Text>
          </div>
        ))}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Text type="secondary">
            {t('organizations.columns.pwa_enabled')}{' '}
            <HelpTooltip helpKey="help.superadmin.customerApp" />
          </Text>
          <Switch
            checked={record.pwa_enabled}
            loading={togglingPwaEnabledId === record.id}
            onChange={(checked) => onTogglePwaEnabled(record, checked)}
            aria-label={t('organizations.pwa_enabled.column_label')}
          />
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Text type="secondary">{t('organizations.columns.xlsx_import')}</Text>
          <XlsxImportOverrideSelect organization={record} onSaved={onXlsxImportSaved} />
        </div>
      </Space>
    ),
  }
}
