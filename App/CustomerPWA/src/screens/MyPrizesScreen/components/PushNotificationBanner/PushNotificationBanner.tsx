/**
 * Opt-in banner for push notifications (HAP-27), shown on MyPrizesScreen —
 * after the visitor has already seen their real prize list, not on first
 * page load (AC1). Renders nothing once the browser doesn't support the
 * Push API, permission was already decided, or the account is subscribed.
 */

import { useTranslation } from 'react-i18next'
import { usePushNotifications } from '../../../../hooks/usePushNotifications'
import { Button } from '../../../../components'
import * as styles from './PushNotificationBanner.styles'

/** Props for {@link PushNotificationBanner}. */
export interface PushNotificationBannerProps {
  accessToken: string
}

/**
 * Renders the push-notification opt-in banner, or nothing if not applicable.
 * @param props - Component props.
 * @param props.accessToken - The authenticated account's JWT access token.
 * @returns The banner markup, or null.
 */
export function PushNotificationBanner({ accessToken }: PushNotificationBannerProps) {
  const { t } = useTranslation()
  const { permission, subscribed, enabling, errorCode, enable } = usePushNotifications(accessToken)

  // Once subscribed, or once permission is settled with nothing left to
  // report, there's nothing more for this banner to show — but a failed
  // enable() attempt sets `permission` to its resolved value too (granted/
  // denied), so an `errorCode` must still keep the banner (and the alert)
  // visible instead of unmounting it out from under the failure.
  if (subscribed || (permission !== 'default' && !errorCode)) return null

  return (
    <aside style={styles.banner}>
      <p style={styles.prompt}>{t('push.prompt')}</p>
      <Button type="button" variant="secondary" onClick={enable} disabled={enabling}>
        {t('push.enableButton')}
      </Button>
      {errorCode && (
        <p role="alert" style={styles.alert}>
          {t(`errors.${errorCode}`, t('errors.generic'))}
        </p>
      )}
    </aside>
  )
}

export default PushNotificationBanner
