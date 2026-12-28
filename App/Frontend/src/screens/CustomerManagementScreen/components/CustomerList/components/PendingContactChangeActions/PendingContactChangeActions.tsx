/**
 * PendingContactChangeActions Component
 * Renders the accept/reject icon buttons for a customer's pending Konto
 * contact-change self-service request, each showing the five proposed
 * values in a tooltip so an organizer can review before acting.
 */

import { Button, Space, Tooltip } from 'antd'
import { CheckOutlined, CloseOutlined } from '@ant-design/icons'
import type { Customer } from '@shared/types'

/**
 * Props for PendingContactChangeActions component.
 */
export interface PendingContactChangeActionsProps {
  pending: NonNullable<Customer['pending_contact_change']>
  acceptLabel: string
  rejectLabel: string
  onAccept: () => void
  onReject: () => void
}

/**
 * PendingContactChangeActions Component
 *
 * Displays accept/reject icon buttons for a customer with a
 * `pending_contact_change`, each wrapped in a Tooltip showing the proposed
 * first name, last name, street, postal code, and city — so accepting or
 * rejecting is never done blind.
 * @param props - Component props.
 * @param props.pending - The customer's pending contact change.
 * @param props.acceptLabel - Translated label for the accept tooltip.
 * @param props.rejectLabel - Translated label for the reject tooltip.
 * @param props.onAccept - Called when the accept button is clicked.
 * @param props.onReject - Called when the reject button is clicked.
 * @returns The accept/reject action buttons.
 */
export function PendingContactChangeActions({
  pending,
  acceptLabel,
  rejectLabel,
  onAccept,
  onReject,
}: PendingContactChangeActionsProps) {
  const proposedValues = (
    <div>
      <div>
        {pending.first_name} {pending.last_name}
      </div>
      <div>{pending.street}</div>
      <div>
        {pending.postal_code} {pending.city}
      </div>
    </div>
  )

  return (
    <Space size="small">
      <Tooltip
        title={
          <>
            <div>{acceptLabel}</div>
            {proposedValues}
          </>
        }
      >
        <Button type="text" icon={<CheckOutlined />} aria-label={acceptLabel} onClick={onAccept} />
      </Tooltip>
      <Tooltip
        title={
          <>
            <div>{rejectLabel}</div>
            {proposedValues}
          </>
        }
      >
        <Button
          type="text"
          danger
          icon={<CloseOutlined />}
          aria-label={rejectLabel}
          onClick={onReject}
        />
      </Tooltip>
    </Space>
  )
}
