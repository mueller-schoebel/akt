import { useEffect, useState } from 'react'
import { Alert } from 'antd'
import { useTranslation } from 'react-i18next'

/**
 * How often the countdown re-renders. The expiry itself is computed
 * client-side from `expiresAt` on every render; this interval just forces a
 * re-render often enough to feel live without per-second precision or a
 * server round-trip (see `Docs/documentation/specs/platform/demo-org.md` §6).
 */
const COUNTDOWN_REFRESH_INTERVAL_MS = 30_000

/** Props for {@link DemoBanner}. */
export interface DemoBannerProps {
  /**
   * ISO timestamp at which the shared demo org will be auto-deleted
   * (`AuthContext`'s `demoExpiresAt`, set only for a session started via the
   * demo flow).
   */
  expiresAt: string
}

/**
 * Formats the time remaining until `expiresAt` as a short, legible string
 * such as "3h 24min" or, once under an hour, just "42min". Returns `null`
 * once the deadline has passed so the caller can render an "expired" state
 * instead.
 * @param expiresAt - ISO timestamp the demo org expires at.
 * @returns `{ hours, minutes }` remaining, or `null` if already expired.
 */
function remainingTime(expiresAt: string): { hours: number; minutes: number } | null {
  const remainingMs = new Date(expiresAt).getTime() - Date.now()
  if (remainingMs <= 0) {
    return null
  }

  const totalMinutes = Math.max(1, Math.round(remainingMs / 60_000))
  return {
    hours: Math.floor(totalMinutes / 60),
    minutes: totalMinutes % 60,
  }
}

/**
 * Banner shown in the org-scoped app shell only for a session started via
 * the "Demo ausprobieren" flow (i.e. whenever `AuthContext`'s
 * `demoExpiresAt` is set). States plainly that the demo org is a single
 * shared sandbox — every visitor sees and can change the same data, by
 * design (see `Docs/documentation/specs/platform/demo-org.md` §6) — and shows a live
 * countdown to expiry, recomputed every 30s from `expiresAt`.
 * @param props - Component props.
 * @param props.expiresAt - ISO timestamp the demo org expires at.
 * @returns A warning `Alert` banner with the shared-sandbox notice and countdown.
 */
export function DemoBanner({ expiresAt }: DemoBannerProps) {
  const { t } = useTranslation('shared')
  const [, forceRerender] = useState(0)

  useEffect(() => {
    const intervalId = setInterval(() => {
      forceRerender((tick) => tick + 1)
    }, COUNTDOWN_REFRESH_INTERVAL_MS)
    return () => clearInterval(intervalId)
  }, [])

  const remaining = remainingTime(expiresAt)
  const countdownText =
    remaining === null
      ? t('demo.expired')
      : remaining.hours > 0
        ? t('demo.expires_in_hours_minutes', { hours: remaining.hours, minutes: remaining.minutes })
        : t('demo.expires_in_minutes', { minutes: remaining.minutes })

  return (
    <Alert
      type="warning"
      showIcon
      banner
      title={t('demo.shared_sandbox_notice')}
      description={countdownText}
    />
  )
}

export default DemoBanner
