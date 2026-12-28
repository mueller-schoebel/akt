/**
 * "My prizes" screen (HAP-23).
 *
 * Reached via `/kunde/<org_slug>/meine-preise` — lists the authenticated
 * account's own prize assignments across every org it has ever claimed a
 * number in (HAP-45), lets the visitor choose a delivery method and
 * address per assignment, and shows a "pending review" notice — with a
 * withdraw action (HAP-44) — when a submitted change is awaiting
 * organizer approval. See the HAP-23 design
 * spec for the direct-edit-vs-pending-approval rule (gated on
 * `status === 'offen'`) that the backend enforces.
 */

import { useMemo, useState } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuthToken } from '../../hooks/useAuthToken'
import { useMyPrizes } from './hooks/useMyPrizes'
import { AssignmentCard } from './components/AssignmentCard'
import { PushNotificationBanner } from './components/PushNotificationBanner'
import { QrCode } from 'lucide-react'
import { PageContainer, ScreenTitle, Section, LoadingAnimation, Button } from '../../components'
import * as styles from './MyPrizesScreen.styles'

/**
 * Renders the "my prizes" list for the authenticated account.
 * @returns The my-prizes screen markup.
 */
export function MyPrizesScreen() {
  const { t } = useTranslation()
  const { orgSlug } = useParams<{ orgSlug: string }>()
  const navigate = useNavigate()
  const { accessToken, restoring } = useAuthToken()
  const { assignments, deliveryMethodsByOrgYear, error, handleSave, handleWithdraw } = useMyPrizes(
    accessToken,
    orgSlug
  )

  const currentYear = useMemo(() => new Date().getFullYear(), [])
  const [selectedYear, setSelectedYear] = useState(currentYear)

  // The year selector always includes the current year, even with no
  // assignments in it yet, so a visitor whose only prizes are from a past
  // year still starts on "this year" and can navigate back to older ones.
  const selectableYears = useMemo(
    () => [...new Set([currentYear, ...(assignments?.map((a) => a.year) ?? [])])].sort(),
    [currentYear, assignments]
  )

  const visibleAssignments = assignments?.filter((a) => a.year === selectedYear) ?? null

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
        <ScreenTitle title={t('myPrizes.title')} />
        <p style={styles.body}>{t('myPrizes.loginRequired')}</p>
        <Link to={`/kunde/${orgSlug}/login`} style={styles.link}>
          {t('account.loginLink')}
        </Link>
      </PageContainer>
    )
  }

  return (
    <PageContainer>
      <ScreenTitle title={t('myPrizes.title')} />
      {/* HAP-48: in-app entry to scan/type a ticket code, so claiming doesn't depend on the OS camera. */}
      <Button type="button" variant="secondary" onClick={() => navigate(`/kunde/${orgSlug}/claim`)} style={styles.scanButton}>
        <QrCode size={18} aria-hidden="true" />
        {t('claim.scan.entryLink')}
      </Button>
      {error && (
        <p role="alert" style={styles.alert}>
          {error}
        </p>
      )}
      {assignments === null && !error && (
        <LoadingAnimation label={t('myPrizes.loading')} size="medium" />
      )}
      {assignments !== null && <PushNotificationBanner accessToken={accessToken} />}
      {assignments?.length === 0 && <p style={styles.body}>{t('myPrizes.empty')}</p>}

      {selectableYears.length > 1 && (
        <Section label={t('myPrizes.yearLabel')}>
          <div role="radiogroup" aria-label={t('myPrizes.yearLabel')} style={styles.yearPillRow}>
            {selectableYears
              .slice()
              .reverse()
              .map((y) => (
                <button
                  key={y}
                  type="button"
                  role="radio"
                  aria-checked={y === selectedYear}
                  onClick={() => setSelectedYear(y)}
                  style={y === selectedYear ? styles.yearPillActive : styles.yearPill}
                >
                  {y}
                </button>
              ))}
          </div>
        </Section>
      )}

      {assignments && assignments.length > 0 && visibleAssignments?.length === 0 && (
        <p style={styles.body}>{t('myPrizes.emptyForYear', { year: selectedYear })}</p>
      )}

      {visibleAssignments?.map((assignment) => (
        <AssignmentCard
          key={assignment.id}
          assignment={assignment}
          deliveryMethods={
            deliveryMethodsByOrgYear[`${assignment.organizationSlug ?? orgSlug}:${assignment.year}`] ??
            []
          }
          onSave={handleSave}
          onWithdraw={handleWithdraw}
        />
      ))}
    </PageContainer>
  )
}

export default MyPrizesScreen
