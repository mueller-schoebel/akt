/**
 * Account screen ("Konto") — the BottomNav's third tab.
 *
 * Logged out, it just renders {@link LoginScreen} directly rather than
 * redirecting to it, so `/konto` always has content and the URL doesn't
 * bounce. Logged in, it shows a logout action, a contact-details
 * self-service form, a preferred-delivery-method selector (HAP-44) — there is no fuller profile screen in this app (see
 * the wireframe-vs-PWA comparison: that's the wireframe's "Profil" screen,
 * out of scope here).
 *
 * The form and the {@link ProfileCard} header deliberately read different
 * halves of the same contact: the form edits the proposed values, the
 * header only organizer-confirmed ones — a submission here awaits review,
 * and the header must not present it as settled.
 */

import { useNavigate, useParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuthToken } from '../../hooks/useAuthToken'
import { useContactForm } from '../../hooks/useContactForm'
import { LoginScreen } from '../LoginScreen'
import { pushSubscriptionService } from '../../services/pushSubscriptionService'
import {
  PageContainer,
  ScreenTitle,
  Button,
  Section,
  LoadingAnimation,
  type AccountDeletedOutcome,
} from '../../components'
import { NotificationSettings } from './components/NotificationSettings'
import { ProfileCard } from './components/ProfileCard'
import { ContactForm } from './components/ContactForm'
import { DangerZone } from './components/DangerZone'
import { DeliveryPreference } from './components/DeliveryPreference'
import * as styles from './KontoScreen.styles'

/**
 * Renders the login form (logged out) or an account panel with a logout
 * action and contact-details self-service form (logged in).
 * @returns The account screen markup.
 */
export function KontoScreen() {
  const { t } = useTranslation()
  const { orgSlug } = useParams<{ orgSlug: string }>()
  const navigate = useNavigate()
  const { accessToken, email, restoring, rememberEmail, clearToken, logout } = useAuthToken()
  const {
    contact,
    values,
    loadError,
    submitError,
    saved,
    saving,
    initialLoadDone,
    handleFieldChange,
    handleSubmit,
    handleRetry,
  } = useContactForm(orgSlug, accessToken, rememberEmail)

  if (restoring) {
    return (
      <PageContainer>
        <LoadingAnimation label={t('common.loading')} />
      </PageContainer>
    )
  }

  if (!accessToken) {
    return <LoginScreen />
  }

  /**
   * Logs out through the shared `logoutSession` (local clear, push cleanup,
   * `/session/logout`; a failure shows the header hint) and returns to the
   * org's calendar.
   */
  const handleLogout = () => {
    void logout()
    navigate(`/kunde/${orgSlug}`)
  }

  /**
   * Clears the in-memory session and returns to the org's calendar after the
   * account itself was just deleted, directly or with its last org's data.
   * No logout call: the deletion's response already deleted the session cookies, and the CustomerAccount
   * this token belongs to no longer exists. Its backend push rows are gone
   * too, so only the browser's own subscription is left to remove.
   * @param outcome - What happened to the org's data, if the account went with it.
   */
  const handleAccountDeleted = (outcome?: AccountDeletedOutcome) => {
    void pushSubscriptionService.removeFromBrowser()
    clearToken()
    navigate(`/kunde/${orgSlug}`, outcome && { state: { accountDeleted: outcome } })
  }

  return (
    <PageContainer>
      <ScreenTitle title={t('konto.title')} />
      <ProfileCard
        firstName={contact?.firstName ?? undefined}
        lastName={contact?.lastName ?? undefined}
        email={contact?.email ?? email}
        onLogout={handleLogout}
      />

      <Section label={t('claim.title')}>
        <Button type="button" variant="secondary" onClick={() => navigate(`/kunde/${orgSlug}/claim`)}>
          {t('claim.scan.entryLink')}
        </Button>
      </Section>

      <Section label={t('konto.contactSectionLabel')}>
        {!initialLoadDone && <LoadingAnimation label={t('common.loading')} />}
        {initialLoadDone && loadError && (
          <>
            <p role="alert" style={styles.alert}>
              {loadError}
            </p>
            <Button variant="secondary" onClick={handleRetry}>
              {t('konto.contactRetryButton')}
            </Button>
          </>
        )}
        {initialLoadDone && !loadError && (
          <>
            {contact?.pendingContactChange ? (
              <p role="status" style={styles.body}>
                {t('konto.contactPendingReview')}
              </p>
            ) : null}
            <ContactForm
              values={values}
              onChange={handleFieldChange}
              onSubmit={handleSubmit}
              saving={saving}
              error={submitError}
              saved={saved}
            />
          </>
        )}
      </Section>

      {orgSlug && (
        <Section label={t('konto.deliveryPreferenceSectionLabel')}>
          <DeliveryPreference orgSlug={orgSlug} accessToken={accessToken} />
        </Section>
      )}

      <Section label={t('konto.notificationsSectionLabel')}>
        <NotificationSettings accessToken={accessToken} />
      </Section>

      {orgSlug && (
        <Section label={t('konto.dangerZone.sectionLabel')}>
          <DangerZone
            orgSlug={orgSlug}
            accessToken={accessToken}
            onAccountDeleted={handleAccountDeleted}
          />
        </Section>
      )}
    </PageContainer>
  )
}

export default KontoScreen
