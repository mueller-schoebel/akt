/**
 * Change-request column for the draw assignment table (HAP-44).
 * Kept separate from getDrawAssignmentColumns, which is at its line budget.
 */

import type { TFunction } from 'i18next'
import type { ColumnType } from 'antd/es/table'
import type { DrawAssignment } from '@shared/types/draw'
import { PendingChangeSummary } from '../../PendingChangeSummary'

/**
 * Builds the "change request" column, sorting rows with an open request first.
 * @param t - Translation function, passed in from the calling component.
 * @returns Ant Design column definition rendering {@link PendingChangeSummary}.
 */
export function getPendingChangeColumn(t: TFunction): ColumnType<DrawAssignment> {
  return {
    title: t('draw.results.col_pending_change'),
    key: 'pending_change_request',
    width: 220,
    sorter: function (a, b) {
      return Number(Boolean(b.pending_change_request)) - Number(Boolean(a.pending_change_request))
    },
    render: function (_, record) {
      return <PendingChangeSummary record={record} t={t} />
    },
  }
}
