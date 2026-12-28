/**
 * Notification-preferences section of the Konto screen (HAP-43).
 *
 * One on/off toggle per notification type — "you won" and "new door open".
 * Mirrors the contact-details form's pattern in {@link KontoScreen}: load on
 * mount, save on change, resolve errors by `error_code` (never a naked
 * backend message).
 */

import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  notificationPreferencesService,
  NotificationPreferencesApiError,
} from '../../../../services/notificationPreferencesService'
import type { NotificationPreferences } from '../../../../services/notificationPreferencesService'
import { LoadingAnimation } from '../../../../components'
import * as styles from './NotificationSettings.styles'

/** Props for {@link NotificationSettings}. */
export interface NotificationSettingsProps {
  accessToken: string
}

type PreferenceKey = keyof NotificationPreferences

const TOGGLES: { key: PreferenceKey; labelKey: string }[] = [
  { key: 'win', labelKey: 'konto.notificationsToggleLabel' },
  { key: 'doorOpen', labelKey: 'konto.notificationsDoorOpenToggleLabel' },
]

/**
 * Renders one push toggle per notification type and persists changes immediately.
 * @param props - Component props.
 * @param props.accessToken - The authenticated account's JWT access token.
 * @returns The notification-settings section markup.
 */
export function NotificationSettings({ accessToken }: NotificationSettingsProps) {
  const { t } = useTranslation()
  const [preferences, setPreferences] = useState<NotificationPreferences | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const [savingKey, setSavingKey] = useState<PreferenceKey | null>(null)

  const resolveError = useCallback(
    (err: unknown) =>
      err instanceof NotificationPreferencesApiError
        ? t(`errors.${err.errorCode}`, t('errors.generic'))
        : t('errors.generic'),
    [t]
  )

  useEffect(() => {
    let cancelled = false
    notificationPreferencesService
      .getPreferences(accessToken)
      .then((result) => {
        if (!cancelled) setPreferences(result)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(resolveError(err))
      })
    return () => {
      cancelled = true
    }
  }, [accessToken, resolveError])

  /**
   * Persists one toggle's new value, reverting it on failure.
   * @param key - Which notification type was toggled.
   * @param nextValue - The toggle's new checked state.
   */
  const handleChange = async (key: PreferenceKey, nextValue: boolean) => {
    if (preferences === null) return
    const previous = preferences
    setPreferences({ ...previous, [key]: nextValue })
    setError(null)
    setSaved(false)
    setSavingKey(key)
    try {
      const persisted = await notificationPreferencesService.updatePreferences(
        { [key]: nextValue },
        accessToken
      )
      setPreferences(persisted)
      setSaved(true)
    } catch (err) {
      setPreferences(previous)
      setError(resolveError(err))
    } finally {
      setSavingKey(null)
    }
  }

  if (preferences === null && error === null) {
    return <LoadingAnimation label={t('common.loading')} />
  }

  return (
    <div>
      {preferences !== null && (
        <>
          <p style={styles.hint}>{t('konto.notificationsSendTimeHint')}</p>
          {TOGGLES.map(({ key, labelKey }) => (
            <label key={key} style={styles.toggleRow}>
              <input
                type="checkbox"
                checked={preferences[key]}
                onChange={(event) => handleChange(key, event.target.checked)}
                disabled={savingKey !== null}
                style={styles.checkbox}
              />
              <span style={styles.toggleLabel}>{t(labelKey)}</span>
            </label>
          ))}
        </>
      )}
      {saved && <p style={styles.savedNotice}>{t('konto.notificationsSaved')}</p>}
      {error && (
        <p role="alert" style={styles.alert}>
          {error}
        </p>
      )}
    </div>
  )
}

export default NotificationSettings
