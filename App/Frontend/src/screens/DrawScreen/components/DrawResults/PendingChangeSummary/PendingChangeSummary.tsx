/**
 * Compact summary of an assignment's open change request (HAP-44): what the
 * customer asked to change (current → requested) and when.
 * Renders nothing when there is no unresolved request.
 */

import { Space, Tag, Tooltip } from 'antd'
import type { TFunction } from 'i18next'
import type { DrawAssignment } from '@shared/types/draw'

/** Props for {@link PendingChangeSummary}. */
export interface PendingChangeSummaryProps {
  record: DrawAssignment
  t: TFunction
}

/**
 * Renders orange tags for a record's requested delivery-method and/or address change.
 * @param props - Component props.
 * @param props.record - The assignment row.
 * @param props.t - Translation function, passed in from the calling column factory.
 * @returns The tags wrapped in a tooltip with the request date, or null.
 */
export function PendingChangeSummary({ record, t }: PendingChangeSummaryProps) {
  const request = record.pending_change_request
  if (!request) return null

  const address = [request.street, [request.postal_code, request.city].filter(Boolean).join(' ')]
    .filter(Boolean)
    .join(', ')
  const requestedAt = new Date(request.requested_at)

  return (
    <Tooltip
      title={
        Number.isNaN(requestedAt.getTime())
          ? undefined
          : t('draw.results.pending_requested_at', { date: requestedAt.toLocaleString() })
      }
    >
      <Space orientation="vertical" size={4}>
        {request.delivery_method && (
          <Tag color="orange">
            {t('draw.results.pending_delivery_method', {
              from: record.delivery_method,
              to: request.delivery_method,
            })}
          </Tag>
        )}
        {address && (
          <Tag color="orange">{t('draw.results.pending_address', { address })}</Tag>
        )}
      </Space>
    </Tooltip>
  )
}

export default PendingChangeSummary
