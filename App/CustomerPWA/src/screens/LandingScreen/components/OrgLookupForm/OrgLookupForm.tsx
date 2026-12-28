/**
 * Manual org lookup — the fallback for a visitor with no QR code at hand.
 *
 * `LandingScreen` reaches a visitor via a stale/broken link or the bare
 * app icon, never a QR code. Without this, someone who knows their org's
 * slug (remembered from a past visit, given by a friend, printed on a
 * flyer without a scannable code) has no in-app way to use it — login/
 * logout alone can't get them anywhere, since neither creates an org
 * link. This deliberately looks up by the exact slug already used in
 * every `/kunde/<slug>` link, not a public "browse all orgs" search —
 * orgs aren't meant to be publicly discoverable, only reachable by
 * whoever already has their link/QR code (see `ADR 0001`).
 */

import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { organizationService, OrganizationApiError } from '../../../../services/organizationService'
import { FormField, Button } from '../../../../components'
import * as styles from './OrgLookupForm.styles'

/**
 * Renders a slug input that navigates to the matching org's calendar.
 * @returns The org-lookup form markup.
 */
export function OrgLookupForm() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [slug, setSlug] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [checking, setChecking] = useState(false)

  /**
   * Validates the entered slug against the public org endpoint and, if it
   * resolves, navigates to that org's calendar.
   * @param event - The form submit event.
   */
  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    const trimmed = slug.trim()
    if (!trimmed) return

    setError(null)
    setChecking(true)
    organizationService
      .getOrganization(trimmed)
      .then((organization) => {
        navigate(`/kunde/${organization.slug}`)
      })
      .catch((err: unknown) => {
        setChecking(false)
        const message =
          err instanceof OrganizationApiError
            ? t(`errors.${err.errorCode}`, t('errors.generic'))
            : t('errors.generic')
        setError(message)
      })
  }

  return (
    <form onSubmit={handleSubmit}>
      <FormField
        label={t('landing.orgLookupLabel')}
        type="text"
        value={slug}
        placeholder={t('landing.orgLookupPlaceholder')}
        onChange={(event) => setSlug(event.target.value)}
      />
      <Button type="submit" disabled={checking} style={styles.submitButton}>
        {t('landing.orgLookupButton')}
      </Button>
      {error && (
        <p role="alert" style={styles.alert}>
          {error}
        </p>
      )}
    </form>
  )
}

export default OrgLookupForm
