/**
 * Notice for an assignment's unresolved change request (HAP-44): what was
 * requested (current → requested), when, and a way to withdraw it.
 */

import { useTranslation } from 'react-i18next'
import type { PendingChangeRequest } from '../../../../services/myPrizesService'
import { Button } from '../../../../components'
import * as styles from './PendingChangeNotice.styles'

/** Props for {@link PendingChangeNotice}. */
export interface PendingChangeNoticeProps {
  currentDeliveryMethod: string
  request: PendingChangeRequest
  busy: boolean
  onWithdraw: () => void
}

/**
 * Renders the pending-review notice with a withdraw action.
 * @param props - Component props.
 * @param props.currentDeliveryMethod - The assignment's confirmed delivery method.
 * @param props.request - The unresolved change request.
 * @param props.busy - Disables the withdraw button while a request is in flight.
 * @param props.onWithdraw - Called when the customer withdraws the request.
 * @returns The notice markup.
 */
export function PendingChangeNotice({
  currentDeliveryMethod,
  request,
  busy,
  onWithdraw,
}: PendingChangeNoticeProps) {
  const { t, i18n } = useTranslation()
  const requestedAt = new Date(request.requestedAt)
  const hasAddress = Boolean(request.street || request.city || request.postalCode)

  return (
    <div role="status" style={styles.container}>
      <p style={styles.title}>{t('myPrizes.pendingReview')}</p>
      {request.deliveryMethod && (
        <p style={styles.detail}>
          {t('myPrizes.pendingDeliveryMethod', {
            from: currentDeliveryMethod,
            to: request.deliveryMethod,
          })}
        </p>
      )}
      {hasAddress && (
        <p style={styles.detail}>
          {t('myPrizes.pendingAddress', {
            address: [request.street, [request.postalCode, request.city].filter(Boolean).join(' ')]
              .filter(Boolean)
              .join(', '),
          })}
        </p>
      )}
      {!Number.isNaN(requestedAt.getTime()) && (
        <p style={styles.detail}>
          {t('myPrizes.pendingRequestedAt', {
            date: requestedAt.toLocaleDateString(i18n.language),
          })}
        </p>
      )}
      <Button type="button" variant="secondary" disabled={busy} onClick={onWithdraw}>
        {t('myPrizes.withdrawRequest')}
      </Button>
    </div>
  )
}

export default PendingChangeNotice
