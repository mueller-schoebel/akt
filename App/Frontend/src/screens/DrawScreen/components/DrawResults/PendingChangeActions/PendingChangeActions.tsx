/**
 * Accept/reject actions for one assignment's pending_change_request (HAP-24).
 * Renders nothing when there is no unresolved change on the record.
 */

import { Space, Button } from 'antd'
import { CheckOutlined, CloseOutlined } from '@ant-design/icons'
import { HelpTooltip } from '@components/HelpTooltip'
import type { DrawAssignment } from '@shared/types/draw'

/** Props for {@link PendingChangeActions}. */
export interface PendingChangeActionsProps {
  record: DrawAssignment
  onAccept: (assignmentId: number) => void
  onReject: (assignmentId: number) => void
}

/**
 * Renders Accept/Reject icon buttons for a record's pending change, if any.
 * @param props - Component props.
 * @param props.record - The assignment row.
 * @param props.onAccept - Called with the assignment id to accept its pending change.
 * @param props.onReject - Called with the assignment id to reject its pending change.
 * @returns The action buttons, or null if there is no pending change.
 */
export function PendingChangeActions({ record, onAccept, onReject }: PendingChangeActionsProps) {
  if (!record.pending_change_request) return null

  return (
    <Space size="small">
      <HelpTooltip helpKey="help.draw.acceptChange">
        <Button type="text" icon={<CheckOutlined />} onClick={() => onAccept(record.id)} />
      </HelpTooltip>
      <HelpTooltip helpKey="help.draw.rejectChange">
        <Button type="text" danger icon={<CloseOutlined />} onClick={() => onReject(record.id)} />
      </HelpTooltip>
    </Space>
  )
}

export default PendingChangeActions
