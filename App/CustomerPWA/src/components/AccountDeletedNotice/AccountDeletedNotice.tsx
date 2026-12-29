/**
 * Confirms, on the page a customer lands on, that their login was deleted
 * together with their last organization's data (#84). The Konto screen that
 * started the deletion is gone by then (logged out), so it hands the outcome
 * over in the router's navigation state.
 */

import { useLocation } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import * as styles from './AccountDeletedNotice.styles'

/** What happened to the organization's data when the login was deleted with it. */
export type AccountDeletedOutcome = 'deleted' | 'anonymized'

/**
 * Renders the confirmation if the current navigation carries an outcome.
 * @returns The notice markup, or `null`.
 */
export function AccountDeletedNotice() {
  const { t } = useTranslation()
  const state = useLocation().state as { accountDeleted?: AccountDeletedOutcome } | null
  if (!state?.accountDeleted) return null
  return (
    <p role="status" style={styles.notice}>
      {state.accountDeleted === 'anonymized'
        ? t('konto.dangerZone.accountGoneAnonymizedMessage')
        : t('konto.dangerZone.accountGoneDeletedMessage')}
    </p>
  )
}

export default AccountDeletedNotice
