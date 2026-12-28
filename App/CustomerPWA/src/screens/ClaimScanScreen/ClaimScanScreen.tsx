/**
 * Claim scan screen (HAP-48, completes HAP-22 AC #2).
 *
 * Reached via `/kunde/<org_slug>/claim` from inside the PWA — the entry
 * point for a visitor who has the app open already, rather than scanning
 * the printed QR code with their phone's stock camera. Scanning the ticket
 * in-app (or typing its code) yields both the claim_secret and the winning
 * number; this screen then hands off to the existing ClaimScreen deep link
 * (`/kunde/<org>/claim/<secret>?number=<n>`), which claims automatically.
 *
 * The scanned string is untrusted: only the parts `parseClaimQrPayload`
 * extracts are used to build an internal route, never the raw URL.
 */

import { useState, type FormEvent } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuthToken } from '../../hooks/useAuthToken'
import { parseClaimQrPayload, buildClaimPath } from '../../utils/parseClaimQrPayload'
import { isValidWinningNumber } from '../../utils/isValidWinningNumber'
import { PageContainer, ScreenTitle, Card, Section, Button, FormField, QrScanner, LoadingAnimation } from '../../components'
import * as styles from './ClaimScanScreen.styles'

/**
 * Renders the in-app ticket scanner with a manual-entry fallback.
 * @returns The claim scan screen markup.
 */
export function ClaimScanScreen() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { orgSlug } = useParams<{ orgSlug: string }>()
  const { accessToken, restoring } = useAuthToken()
  const [scanning, setScanning] = useState(false)
  const [codeInput, setCodeInput] = useState('')
  const [numberInput, setNumberInput] = useState('')
  const [error, setError] = useState<string | null>(null)

  /**
   * Accepts a scanned QR string if it's a claim code and continues to the claim.
   * @param raw - The decoded QR content.
   * @returns `true` if accepted (stops scanning), `false` to keep scanning.
   */
  const handleDetect = (raw: string) => {
    const payload = parseClaimQrPayload(raw, orgSlug)
    if (!payload) {
      setError(t('claim.scan.invalidCode'))
      return false
    }
    navigate(buildClaimPath(payload))
    return true
  }

  /**
   * Parses the manually-entered code (URL or bare secret) and continues to the claim.
   * @param event - The form submit event.
   */
  const handleManualSubmit = (event: FormEvent) => {
    event.preventDefault()
    const payload = parseClaimQrPayload(codeInput, orgSlug)
    if (!payload) {
      setError(t('claim.scan.invalidCode'))
      return
    }
    const typedNumber = Number(numberInput)
    if (payload.number === null && numberInput && isValidWinningNumber(typedNumber)) {
      payload.number = typedNumber
    }
    navigate(buildClaimPath(payload))
  }

  const redirectParam = `redirect=${encodeURIComponent(`/kunde/${orgSlug}/claim`)}`

  if (restoring) {
    return (
      <PageContainer>
        <LoadingAnimation label={t('common.loading')} />
      </PageContainer>
    )
  }

  if (!accessToken) {
    return (
      <PageContainer>
        <ScreenTitle title={t('claim.scan.title')} />
        <Card>
          <p style={styles.body}>{t('claim.loginRequired')}</p>
          <div style={styles.linkRow}>
            <Link to={`/kunde/${orgSlug}/register?${redirectParam}`} style={styles.link}>
              {t('account.registerLink')}
            </Link>
            <Link to={`/kunde/${orgSlug}/login?${redirectParam}`} style={styles.link}>
              {t('account.loginLink')}
            </Link>
          </div>
        </Card>
      </PageContainer>
    )
  }

  return (
    <PageContainer>
      <ScreenTitle title={t('claim.scan.title')} />
      <Card>
        <p style={styles.body}>{t('claim.scan.intro')}</p>
        {scanning ? (
          <QrScanner onDetect={handleDetect} onCancel={() => setScanning(false)} />
        ) : (
          <Button
            type="button"
            onClick={() => {
              setError(null)
              setScanning(true)
            }}
          >
            {t('claim.scan.startButton')}
          </Button>
        )}
      </Card>

      <Section label={t('claim.scan.manualSectionLabel')}>
        <form onSubmit={handleManualSubmit}>
          <FormField
            label={t('claim.codeLabel')}
            placeholder={t('claim.codePlaceholder')}
            value={codeInput}
            onChange={(event) => setCodeInput(event.target.value)}
            autoComplete="off"
            autoCapitalize="off"
            spellCheck={false}
          />
          <FormField
            label={t('claim.numberLabel')}
            placeholder={t('claim.numberPlaceholder')}
            type="number"
            inputMode="numeric"
            value={numberInput}
            onChange={(event) => setNumberInput(event.target.value)}
          />
          <Button type="submit">{t('claim.scan.continueButton')}</Button>
        </form>
      </Section>

      {error && (
        <p role="alert" style={styles.alert}>
          {error}
        </p>
      )}
    </PageContainer>
  )
}

export default ClaimScanScreen
