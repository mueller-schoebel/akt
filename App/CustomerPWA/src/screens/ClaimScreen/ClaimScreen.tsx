/**
 * Claim landing screen (HAP-22, Account Mode).
 *
 * Reached via `/kunde/<org_slug>/claim/<secret>` — either scanned from a
 * printed QR code or navigated to manually. The claim_secret always comes
 * from the URL path, never a form field. The winning number, required
 * alongside it (see the design spec's confirmed usability decision), comes
 * from a `?number=` query param when the QR encodes it — in which case the
 * claim fires automatically — or from a manually-entered field otherwise.
 * If the visitor isn't authenticated yet, they're pointed at register/login
 * with a `redirect` param that brings them back here afterward. The manual
 * form also offers an optional preferred delivery method (HAP-44); an
 * auto-claim from a QR link skips it — it can be set later on the Konto screen.
 */

import { useEffect, useState, type FormEvent } from 'react'
import { useParams, useSearchParams, Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuthToken } from '../../hooks/useAuthToken'
import { customerAccountService, CustomerAccountApiError } from '../../services/customerAccountService'
import { deliveryPreferenceService } from '../../services/deliveryPreferenceService'
import { isValidWinningNumber } from '../../utils/isValidWinningNumber'
import { PageContainer, ScreenTitle, Card, Button, LoadingAnimation } from '../../components'
import * as styles from './ClaimScreen.styles'

/**
 * Renders the claim landing screen for the org/secret in the current URL.
 * @returns The claim screen markup.
 */
export function ClaimScreen() {
  const { t } = useTranslation()
  const { orgSlug, secret } = useParams<{ orgSlug: string; secret: string }>()
  const [searchParams] = useSearchParams()
  const { accessToken, restoring } = useAuthToken()
  const numberFromQuery = searchParams.get('number')
  const [numberInput, setNumberInput] = useState(numberFromQuery ?? '')
  const [result, setResult] = useState<{ number: number } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [deliveryMethods, setDeliveryMethods] = useState<string[]>([])
  const [preferredDeliveryMethod, setPreferredDeliveryMethod] = useState('')

  /**
   * Submits the claim for the current org/secret with the given winning number.
   * @param winningNumber - The winning number to claim alongside `secret`.
   * @param deliveryMethod - Optional preferred delivery method to store with the claim.
   */
  const submitClaim = (winningNumber: number, deliveryMethod?: string) => {
    if (!accessToken || !orgSlug || !secret) return

    setError(null)
    customerAccountService
      .claim(orgSlug, secret, winningNumber, accessToken, deliveryMethod)
      .then((claimed) => setResult(claimed))
      .catch((err: unknown) => {
        const message =
          err instanceof CustomerAccountApiError
            ? t(`errors.${err.errorCode}`, t('errors.generic'))
            : t('errors.generic')
        setError(message)
      })
  }

  // Options for the optional delivery-method select. Purely a convenience:
  // if this fails the select is simply not shown and the claim still works.
  useEffect(() => {
    if (!accessToken || !orgSlug) return
    let cancelled = false
    deliveryPreferenceService
      .getPreference(orgSlug, accessToken)
      .then((result) => {
        if (!cancelled) setDeliveryMethods(result.availableMethods)
      })
      .catch(() => {
        if (!cancelled) setDeliveryMethods([])
      })
    return () => {
      cancelled = true
    }
  }, [accessToken, orgSlug])

  useEffect(() => {
    if (!accessToken || !numberFromQuery) return
    const parsed = Number(numberFromQuery)
    if (isValidWinningNumber(parsed)) submitClaim(parsed)
  }, [accessToken, orgSlug, secret, numberFromQuery])

  /**
   * Validates the manually-entered number and submits the claim.
   * @param event - The form submit event.
   */
  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    const parsed = Number(numberInput)
    if (!isValidWinningNumber(parsed)) {
      setError(t('claim.invalidNumber'))
      return
    }
    submitClaim(parsed, preferredDeliveryMethod)
  }

  const currentPath = `/kunde/${orgSlug}/claim/${secret}`
  const redirectParam = `redirect=${encodeURIComponent(currentPath)}`

  return (
    <PageContainer>
      <ScreenTitle title={t('claim.title')} />
      <Card>
        {restoring && <LoadingAnimation label={t('common.loading')} />}

        {!accessToken && !restoring && (
          <>
            <p style={styles.body}>{t('claim.loginRequired')}</p>
            <div style={styles.linkRow}>
              <Link to={`/kunde/${orgSlug}/register?${redirectParam}`} style={styles.link}>
                {t('account.registerLink')}
              </Link>
              <Link to={`/kunde/${orgSlug}/login?${redirectParam}`} style={styles.link}>
                {t('account.loginLink')}
              </Link>
            </div>
          </>
        )}

        {accessToken && !result && numberFromQuery && !error && (
          <LoadingAnimation label={t('common.loading')} />
        )}

        {accessToken && !result && (!numberFromQuery || error) && (
          <form onSubmit={handleSubmit}>
            <label style={styles.label}>
              <span style={styles.labelText}>{t('claim.numberLabel')}</span>
              <input
                type="number"
                value={numberInput}
                placeholder={t('claim.numberPlaceholder')}
                onChange={(event) => setNumberInput(event.target.value)}
                aria-describedby={error ? 'claim-number-error' : undefined}
                style={styles.input}
              />
            </label>
            {deliveryMethods.length > 0 && (
              <label style={styles.label}>
                <span style={styles.labelText}>{t('claim.deliveryPreferenceLabel')}</span>
                <select
                  value={preferredDeliveryMethod}
                  onChange={(event) => setPreferredDeliveryMethod(event.target.value)}
                  style={styles.input}
                >
                  <option value="">{t('claim.deliveryPreferenceNone')}</option>
                  {deliveryMethods.map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <Button type="submit">{t('claim.claimButton')}</Button>
          </form>
        )}

        {error && (
          <p id="claim-number-error" role="alert" style={styles.alert}>
            {error}
          </p>
        )}
        {result && (
          <p style={styles.success}>{t('claim.success', { number: result.number })}</p>
        )}
      </Card>
    </PageContainer>
  )
}

export default ClaimScreen
