/**
 * Public, unauthenticated Advent-calendar screen (HAP-20).
 *
 * Leads with today's door and treats the full year as an archive below it,
 * rather than presenting 24 equal tiles with no sense of what day it is.
 *
 * Reads the org slug directly from the URL path (`/kunde/<org_slug>`) —
 * no router dependency for this single-screen ticket (see the design spec's
 * "Out of scope" section).
 */

import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  publicCalendarService,
  PublicCalendarApiError,
  type PublicCalendarDoor,
} from '../../services/publicCalendarService'
import { useWatchedNumbers } from '../../hooks/useWatchedNumbers'
import { WatchedNumberForm } from './components/WatchedNumberForm'
import { WatchedNumberTicket } from './components/WatchedNumberTicket'
import { TodayDoor } from './components/TodayDoor'
import { DoorGrid } from './components/DoorGrid'
import { PageContainer, ScreenTitle, Section } from '../../components'
import { getOrgSlugFromPath } from '../../utils/getOrgSlugFromPath'
import * as styles from './PublicCalendarScreen.styles'

/**
 * Renders the current year's Advent calendar for the organization
 * identified by the current URL.
 * @returns The public calendar screen markup.
 */
export function PublicCalendarScreen() {
  const { t } = useTranslation()
  const year = new Date().getFullYear()
  const [doors, setDoors] = useState<PublicCalendarDoor[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [heroDay, setHeroDay] = useState<number | null>(null)
  const orgSlug = getOrgSlugFromPath(window.location.pathname)
  const { watchedNumbers, addNumber, removeNumber } = useWatchedNumbers(orgSlug ?? '', year)

  // "Today" is the highest unlocked door in the data we already have. The
  // backend folds the org's demo calendar clock into `locked`, so this
  // stays correct for demo orgs — which `new Date().getDate()` would not.
  const todayDay = useMemo(() => {
    const unlocked = doors?.filter((door) => !door.locked) ?? []
    return unlocked.length > 0 ? Math.max(...unlocked.map((door) => door.day)) : null
  }, [doors])

  const todayDoor = doors?.find((door) => door.day === todayDay) ?? null

  useEffect(() => {
    if (!orgSlug) {
      setError(t('errors.organization.not_found'))
      return
    }

    let cancelled = false
    setError(null)
    setDoors(null)

    publicCalendarService
      .getCalendar(orgSlug)
      .then((result) => {
        if (!cancelled) setDoors(result)
      })
      .catch((err: unknown) => {
        if (cancelled) return
        const message =
          err instanceof PublicCalendarApiError
            ? t(`errors.${err.errorCode}`, t('errors.generic'))
            : t('errors.generic')
        setError(message)
      })

    return () => {
      cancelled = true
    }
  }, [orgSlug, year, t])

  return (
    <PageContainer>
      <ScreenTitle title={t('calendar.title')} />
      {error && (
        <p role="alert" style={styles.alert}>
          {error}
        </p>
      )}
      {!error && !doors && (
        <TodayDoor
          loading
          door={null}
          watchedNumbers={watchedNumbers}
          onOpen={setHeroDay}
        />
      )}

      {doors && (
        <TodayDoor door={todayDoor} watchedNumbers={watchedNumbers} onOpen={setHeroDay} />
      )}

      {orgSlug && (
        <Section label={t('watchlist.sectionLabel')}>
          <WatchedNumberForm onAdd={addNumber} />

          {watchedNumbers.length > 0 && (
            <ul aria-label={t('watchlist.watchedListLabel')} style={styles.watchedList}>
              {watchedNumbers.map((n) => (
                <WatchedNumberTicket key={n} number={n} onRemove={removeNumber} />
              ))}
            </ul>
          )}
        </Section>
      )}

      {doors && (
        <Section label={t('calendar.archiveLabel')}>
          <DoorGrid
            doors={doors}
            watchedNumbers={watchedNumbers}
            todayDay={todayDay}
            openDay={heroDay}
            onOpenDayChange={setHeroDay}
          />
        </Section>
      )}
    </PageContainer>
  )
}

export default PublicCalendarScreen
