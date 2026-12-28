/**
 * One prize assignment row within MyPrizesScreen: status, a delivery-method
 * selector with an explicit save / "request change" action, and a notice
 * for an unresolved change request that the customer can withdraw
 * (HAP-23, HAP-44).
 */

import { useEffect, useState, type ChangeEvent } from 'react'
import { useTranslation } from 'react-i18next'
import type { Assignment, DeliveryMethod } from '../../../../services/myPrizesService'
import { Button, Card, Modal } from '../../../../components'
import { PendingChangeNotice } from '../PendingChangeNotice'
import * as styles from './AssignmentCard.styles'

const STATUS_STYLES: Record<string, typeof styles.statusOffen> = {
  offen: styles.statusOffen,
  verteilt: styles.statusVerteilt,
  problem: styles.statusProblem,
}

/** Props for {@link AssignmentCard}. */
export interface AssignmentCardProps {
  assignment: Assignment
  deliveryMethods: DeliveryMethod[]
  onSave: (assignmentId: number, deliveryMethod: string) => Promise<void>
  onWithdraw: (assignmentId: number) => Promise<void>
}

/**
 * Renders one assignment's status, delivery-method selector, and pending notice.
 *
 * While the assignment is "offen" a saved method applies directly; once the
 * organizer has started processing it, saving becomes a change request that
 * needs confirmation first. A "verteilt" prize can't be changed at all, and
 * while a request is pending the selector is locked until it's resolved or
 * withdrawn.
 * @param props - Component props.
 * @param props.assignment - The assignment to render.
 * @param props.deliveryMethods - The org's configured delivery methods.
 * @param props.onSave - Called with the assignment id and chosen delivery method;
 *   rejects on failure so the selector can revert to the last saved value.
 * @param props.onWithdraw - Called with the assignment id to withdraw its pending request.
 * @returns The assignment card markup.
 */
export function AssignmentCard({
  assignment,
  deliveryMethods,
  onSave,
  onWithdraw,
}: AssignmentCardProps) {
  const { t } = useTranslation()
  const [selected, setSelected] = useState(assignment.deliveryMethod)
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)

  // Resync after a save/withdraw replaced the assignment: a stored request
  // leaves assignment.deliveryMethod unchanged, so the select must fall
  // back to the confirmed value rather than keep the proposed one.
  useEffect(() => {
    setSelected(assignment.deliveryMethod)
  }, [assignment.deliveryMethod, assignment.pendingChangeRequest])

  const isDistributed = assignment.status === 'verteilt'
  const isDirect = assignment.status === 'offen'
  const locked = isDistributed || assignment.pendingChangeRequest !== null || busy

  // If `selected` (a custom value, or a value from a year whose delivery
  // methods differ) isn't one of the fetched options, the browser would
  // otherwise silently render a different option as "selected" while React
  // still thinks `selected` holds the real value — show it as its own
  // option instead of hiding the mismatch.
  const options = deliveryMethods.some((method) => method.name === selected)
    ? deliveryMethods
    : [{ id: -1, name: selected, isDefault: false }, ...deliveryMethods]

  /** Saves (or requests) the selected method, reverting the selection on failure. */
  const submit = async () => {
    setConfirming(false)
    setBusy(true)
    try {
      await onSave(assignment.id, selected)
    } catch {
      setSelected(assignment.deliveryMethod)
    } finally {
      setBusy(false)
    }
  }

  /** Withdraws the pending request; errors are surfaced by the screen. */
  const withdraw = async () => {
    setBusy(true)
    try {
      await onWithdraw(assignment.id)
    } catch {
      // The hook already set a translated screen-level error.
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      {assignment.organizationName && (
        <p style={styles.orgLabel}>{assignment.organizationName}</p>
      )}
      <h2 style={styles.itemName}>{assignment.itemName ?? t('myPrizes.unnamedPrize')}</h2>
      {assignment.donorName && (
        <p style={styles.meta}>
          {t('myPrizes.donorLabel')}: {assignment.donorName}
        </p>
      )}
      <p style={styles.meta}>
        {t('calendar.winningNumberLabel')}: {assignment.winningNumber}
      </p>
      <span style={STATUS_STYLES[assignment.status] ?? styles.statusOffen}>
        {t(`myPrizes.status.${assignment.status}`)}
      </span>

      <label style={styles.label}>
        <span style={styles.labelText}>{t('myPrizes.deliveryMethodLabel')}</span>
        <select
          value={selected}
          onChange={(event: ChangeEvent<HTMLSelectElement>) => setSelected(event.target.value)}
          disabled={locked}
          style={styles.select}
        >
          {options.map((method) => (
            <option key={method.id} value={method.name}>
              {method.name}
            </option>
          ))}
        </select>
      </label>

      {isDistributed && <p style={styles.hint}>{t('myPrizes.distributedLocked')}</p>}

      {!locked && selected !== assignment.deliveryMethod && (
        <Button type="button" onClick={isDirect ? submit : () => setConfirming(true)}>
          {isDirect ? t('myPrizes.saveDeliveryMethod') : t('myPrizes.requestChange')}
        </Button>
      )}

      {assignment.pendingChangeRequest && (
        <PendingChangeNotice
          currentDeliveryMethod={assignment.deliveryMethod}
          request={assignment.pendingChangeRequest}
          busy={busy}
          onWithdraw={withdraw}
        />
      )}

      {confirming && (
        <Modal title={t('myPrizes.requestChangeConfirmTitle')} onClose={() => setConfirming(false)}>
          <p style={styles.modalBody}>
            {t('myPrizes.requestChangeConfirmBody', {
              from: assignment.deliveryMethod,
              to: selected,
            })}
          </p>
          <div style={styles.modalActions}>
            <Button type="button" variant="secondary" onClick={() => setConfirming(false)}>
              {t('common.cancel')}
            </Button>
            <Button type="button" onClick={submit}>
              {t('myPrizes.requestChange')}
            </Button>
          </div>
        </Modal>
      )}
    </Card>
  )
}

export default AssignmentCard
