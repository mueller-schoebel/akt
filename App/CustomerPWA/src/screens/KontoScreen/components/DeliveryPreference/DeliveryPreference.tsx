/**
 * Preferred-delivery-method section of the Konto screen (HAP-44).
 *
 * Lets a customer choose (or change) their default delivery method for the
 * current org at any time — independent of whether they've won anything
 * yet. Saving also switches every still-"offen" prize directly; prizes
 * already being processed need a per-prize change request on MyPrizesScreen.
 */

import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  deliveryPreferenceService,
  DeliveryPreferenceApiError,
  type DeliveryPreference as Preference,
} from '../../../../services/deliveryPreferenceService'
import { Button, LoadingAnimation } from '../../../../components'
import * as styles from './DeliveryPreference.styles'

/** Props for {@link DeliveryPreference}. */
export interface DeliveryPreferenceProps {
  orgSlug: string
  accessToken: string
}

/**
 * Renders the preferred-delivery-method selector with a save action.
 * @param props - Component props.
 * @param props.orgSlug - The organization's public slug.
 * @param props.accessToken - The authenticated account's JWT access token.
 * @returns The delivery-preference section markup.
 */
export function DeliveryPreference({ orgSlug, accessToken }: DeliveryPreferenceProps) {
  const { t } = useTranslation()
  const [preference, setPreference] = useState<Preference | null>(null)
  const [selected, setSelected] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [savedMessage, setSavedMessage] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const resolveError = useCallback(
    (err: unknown) =>
      err instanceof DeliveryPreferenceApiError
        ? t(`errors.${err.errorCode}`, t('errors.generic'))
        : t('errors.generic'),
    [t]
  )

  useEffect(() => {
    let cancelled = false
    deliveryPreferenceService
      .getPreference(orgSlug, accessToken)
      .then((result) => {
        if (cancelled) return
        setPreference(result)
        setSelected(result.preferredDeliveryMethod ?? '')
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(resolveError(err))
      })
    return () => {
      cancelled = true
    }
  }, [orgSlug, accessToken, resolveError])

  /** Persists the selected method and reports how many open prizes it switched. */
  const handleSave = async () => {
    setError(null)
    setSavedMessage(null)
    setSaving(true)
    try {
      const result = await deliveryPreferenceService.setPreference(orgSlug, selected, accessToken)
      setPreference(result)
      setSavedMessage(
        result.appliedCount
          ? t('konto.deliveryPreferenceSavedApplied', { count: result.appliedCount })
          : t('konto.deliveryPreferenceSaved')
      )
    } catch (err) {
      setError(resolveError(err))
    } finally {
      setSaving(false)
    }
  }

  if (preference === null && error === null) {
    return <LoadingAnimation label={t('common.loading')} />
  }

  const options = preference?.availableMethods ?? []

  return (
    <div>
      {preference !== null && options.length === 0 && (
        <p style={styles.hint}>{t('konto.deliveryPreferenceUnavailable')}</p>
      )}
      {options.length > 0 && (
        <>
          <p style={styles.hint}>{t('konto.deliveryPreferenceHint')}</p>
          <label style={styles.label}>
            <span style={styles.labelText}>{t('myPrizes.deliveryMethodLabel')}</span>
            <select
              value={selected}
              onChange={(event) => setSelected(event.target.value)}
              disabled={saving}
              style={styles.select}
            >
              {!preference?.preferredDeliveryMethod && (
                <option value="">{t('konto.deliveryPreferenceNone')}</option>
              )}
              {options.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <Button
            type="button"
            onClick={handleSave}
            disabled={saving || !selected || selected === preference?.preferredDeliveryMethod}
          >
            {t('konto.deliveryPreferenceSaveButton')}
          </Button>
        </>
      )}
      {savedMessage && <p style={styles.savedNotice}>{savedMessage}</p>}
      {error && (
        <p role="alert" style={styles.alert}>
          {error}
        </p>
      )}
    </div>
  )
}

export default DeliveryPreference
