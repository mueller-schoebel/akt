/**
 * Landing/fallback screen — the app's catch-all for any path outside the
 * org-scoped `/kunde/:orgSlug/...` routes (a stale bookmark, a mistyped or
 * truncated QR-code URL, or the bare root `/`).
 *
 * Never a dead end: it resolves where the visitor should actually go from
 * their login state and, once logged in, from the orgs their account has
 * ever claimed a prize in (`myOrganizationsService`, the same source the
 * `OrgSwitcher` uses):
 * - logged out: a short explanation, a link to the global `/login`, and
 *   `OrgLookupForm` for a visitor who knows their org's slug but has no
 *   QR code at hand (installed-PWA visitors especially — there's no
 *   address bar to type a URL into, and login/logout alone can't create
 *   an org link).
 * - logged in, 0 linked orgs: an honest "nothing here yet" message, plus
 *   the same `OrgLookupForm` — logging out and back in would just loop
 *   back here, since neither action links an org. `AppHeader` already
 *   renders a logout action whenever an account is logged in with no org
 *   context (see its docstring), so this screen doesn't need its own.
 * - logged in, 1 linked org: silently redirected there — no extra click.
 * - logged in, 2+ linked orgs: a picker, reusing the same org list.
 */

import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useAuthToken } from '../../hooks/useAuthToken'
import { myOrganizationsService, type MyOrganization } from '../../services/myOrganizationsService'
import { PageContainer, ScreenTitle, Card, LoadingAnimation } from '../../components'
import { OrgLookupForm } from './components/OrgLookupForm'
import * as styles from './LandingScreen.styles'

/**
 * Renders the catch-all landing screen and resolves the next step.
 * @returns The landing screen markup.
 */
export function LandingScreen() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { accessToken, restoring } = useAuthToken()
  const [organizations, setOrganizations] = useState<MyOrganization[] | null>(null)

  useEffect(() => {
    if (!accessToken) return
    let cancelled = false
    myOrganizationsService
      .listMyOrganizations(accessToken)
      .then((result) => {
        if (!cancelled) setOrganizations(result)
      })
      .catch(() => {
        // A failed lookup degrades to "nothing linked yet", the same
        // honest empty state as a brand-new account — not a scary error.
        if (!cancelled) setOrganizations([])
      })
    return () => {
      cancelled = true
    }
  }, [accessToken])

  useEffect(() => {
    if (organizations?.length === 1) {
      navigate(`/kunde/${organizations[0].slug}`, { replace: true })
    }
  }, [organizations, navigate])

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
        <Card>
          <p style={styles.body}>{t('landing.notFoundLoggedOut')}</p>
          <Link to="/login" style={styles.link}>
            {t('landing.loginLink')}
          </Link>
        </Card>
        <Card>
          <OrgLookupForm />
        </Card>
      </PageContainer>
    )
  }

  if (organizations === null || organizations.length === 1) {
    return (
      <PageContainer>
        <LoadingAnimation label={t('landing.loading')} size="medium" />
      </PageContainer>
    )
  }

  if (organizations.length === 0) {
    return (
      <PageContainer>
        <Card>
          <p style={styles.body}>{t('landing.emptyLoggedIn')}</p>
        </Card>
        <Card>
          <OrgLookupForm />
        </Card>
      </PageContainer>
    )
  }

  return (
    <PageContainer>
      <ScreenTitle title={t('landing.pickerLabel')} />
      <div style={styles.orgList}>
        {organizations.map((org) => (
          <Link key={org.slug} to={`/kunde/${org.slug}`} style={styles.orgRow}>
            {org.name}
          </Link>
        ))}
      </div>
    </PageContainer>
  )
}

export default LandingScreen
