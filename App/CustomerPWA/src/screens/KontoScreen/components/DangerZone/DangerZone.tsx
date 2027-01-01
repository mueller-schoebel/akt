/**
 * Konto screen's account/org-data deletion section (HAP-50).
 *
 * Two self-service destructive actions, each behind its own confirm
 * {@link Modal}: erase this account's data in the current org (deleted
 * outright, or anonymized instead if a draw has already taken place for one
 * of the numbers — GDPR
 * Art. 17(3)(b)), and delete the account entirely across every org. The first
 * one deletes the account as well if no other org uses it (#84).
 */

import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  accountDeletionService,
  AccountDeletionApiError,
} from '../../../../services/accountDeletionService'
import { Button, Modal, type AccountDeletedOutcome } from '../../../../components'
import * as styles from './DangerZone.styles'

/** Props for {@link DangerZone}. */
export interface DangerZoneProps {
  orgSlug: string
  accessToken: string
  onAccountDeleted: (outcome?: AccountDeletedOutcome) => void
}

type ConfirmTarget = 'orgData' | 'account' | null

/**
 * Renders the two destructive self-service actions and their confirm dialogs.
 * @param props - Component props.
 * @param props.orgSlug - The current organization's public slug.
 * @param props.accessToken - The authenticated account's JWT access token.
 * @param props.onAccountDeleted - Called once the account is gone, by either action;
 * with the outcome for the org's data if it went with that.
 * @returns The danger-zone section markup.
 */
export function DangerZone({ orgSlug, accessToken, onAccountDeleted }: DangerZoneProps) {
  const { t } = useTranslation()
  const [confirming, setConfirming] = useState<ConfirmTarget>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [orgDataMessage, setOrgDataMessage] = useState<string | null>(null)

  const resolveError = useCallback(
    (err: unknown) =>
      err instanceof AccountDeletionApiError
        ? t(`errors.${err.errorCode}`, t('errors.generic'))
        : t('errors.generic'),
    [t]
  )

  /**
   * Erases (or anonymizes) this account's data in the current org. Hands off
   * to the caller if that deleted the account too: its session is over.
   */
  const handleConfirmOrgData = async () => {
    setBusy(true)
    setError(null)
    try {
      const result = await accountDeletionService.deleteOrgData(orgSlug, accessToken)
      if (result.accountDeleted) {
        onAccountDeleted(result.anonymized ? 'anonymized' : 'deleted')
        return
      }
      setOrgDataMessage(
        result.anonymized
          ? t('konto.dangerZone.deleteOrgDataAnonymizedMessage')
          : result.deleted
            ? t('konto.dangerZone.deleteOrgDataDeletedMessage')
            : t('konto.dangerZone.deleteOrgDataNothingMessage')
      )
      setConfirming(null)
    } catch (err) {
      setError(resolveError(err))
    } finally {
      setBusy(false)
    }
  }

  /** Deletes the account entirely and hands off to the caller. */
  const handleConfirmAccount = async () => {
    setBusy(true)
    setError(null)
    try {
      await accountDeletionService.deleteAccount(accessToken)
      onAccountDeleted()
    } catch (err) {
      setError(resolveError(err))
      setBusy(false)
    }
  }

  return (
    <div style={styles.container}>
      <Button
        type="button"
        variant="secondary"
        style={styles.dangerButton}
        onClick={() => setConfirming('orgData')}
      >
        {t('konto.dangerZone.deleteOrgDataButton')}
      </Button>
      {orgDataMessage && (
        <p role="status" style={styles.notice}>
          {orgDataMessage}
        </p>
      )}

      <Button
        type="button"
        variant="secondary"
        style={styles.dangerButton}
        onClick={() => setConfirming('account')}
      >
        {t('konto.dangerZone.deleteAccountButton')}
      </Button>

      {error && (
        <p role="alert" style={styles.alert}>
          {error}
        </p>
      )}

      {confirming === 'orgData' && (
        <Modal
          title={t('konto.dangerZone.deleteOrgDataConfirmTitle')}
          onClose={() => setConfirming(null)}
        >
          <p style={styles.modalBody}>{t('konto.dangerZone.deleteOrgDataConfirmBody')}</p>
          <div style={styles.modalActions}>
            <Button type="button" variant="secondary" onClick={() => setConfirming(null)}>
              {t('common.cancel')}
            </Button>
            <Button
              type="button"
              style={styles.dangerButton}
              disabled={busy}
              onClick={handleConfirmOrgData}
            >
              {t('konto.dangerZone.deleteOrgDataConfirmButton')}
            </Button>
          </div>
        </Modal>
      )}

      {confirming === 'account' && (
        <Modal
          title={t('konto.dangerZone.deleteAccountConfirmTitle')}
          onClose={() => setConfirming(null)}
        >
          <p style={styles.modalBody}>{t('konto.dangerZone.deleteAccountConfirmBody')}</p>
          <div style={styles.modalActions}>
            <Button type="button" variant="secondary" onClick={() => setConfirming(null)}>
              {t('common.cancel')}
            </Button>
            <Button
              type="button"
              style={styles.dangerButton}
              disabled={busy}
              onClick={handleConfirmAccount}
            >
              {t('konto.dangerZone.deleteAccountConfirmButton')}
            </Button>
          </div>
        </Modal>
      )}
    </div>
  )
}

export default DangerZone
