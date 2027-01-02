/**
 * TicketMobileCard
 * Builds the compact/expanded card content for a single ticket, used by
 * TicketList's `renderMobileCard` prop on mobile viewports.
 */

import { Space, Tag, Typography } from 'antd'
import { QrcodeOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import type { EntityCardRenderResult } from '@components/EntityList/EntityCardList'
import { CustomerOriginTag } from '@shared/components/CustomerOriginTag'
import { LateClaimTag } from '@shared/components/LateClaimTag'
import type { WinningNumberListItem } from '@shared/types'
import { HelpTooltip } from '@components/HelpTooltip'

const { Text } = Typography

/**
 * Builds the compact and expanded card content for a ticket record.
 * @param record - The ticket to render.
 * @param t - Translation function.
 * @param language - Active i18n language, for date formatting.
 * @returns Compact (number, status) and expanded (claim URL, created date) JSX.
 */
export function renderTicketMobileCard(
  record: WinningNumberListItem,
  t: TFunction,
  language: string
): EntityCardRenderResult {
  return {
    compact: (
      <Space wrap>
        <QrcodeOutlined />
        <Text strong>{record.number}</Text>
        {record.customer_name ? (
          <Space size={4} wrap>
            <Tag color="green">{t('tickets.status.assigned')}</Tag>
            <Text>{record.customer_name}</Text>
            <CustomerOriginTag origin={record.customer_data_origin} />
            <LateClaimTag claimedAt={record.late_claimed_at} />
          </Space>
        ) : (
          <Tag>{t('tickets.status.unassigned')}</Tag>
        )}
      </Space>
    ),
    expanded: (
      <Space orientation="vertical" size="small" style={{ width: '100%' }}>
        <Text type="secondary">
          {t('tickets.columns.status')} <HelpTooltip helpKey="help.tickets.status" />{' '}
          {record.customer_name ? (
            <Tag color="green">{t('tickets.status.assigned')}</Tag>
          ) : (
            <Tag>{t('tickets.status.unassigned')}</Tag>
          )}
        </Text>
        <Text type="secondary">
          {t('tickets.columns.claim_url')} <HelpTooltip helpKey="help.tickets.claimUrl" />
        </Text>
        <Text
          copyable={{ text: record.claim_url }}
          type="secondary"
          ellipsis={{ tooltip: record.claim_url }}
        >
          {record.claim_url}
        </Text>
        <Text type="secondary">{new Date(record.created_at).toLocaleDateString(language)}</Text>
      </Space>
    ),
  }
}
