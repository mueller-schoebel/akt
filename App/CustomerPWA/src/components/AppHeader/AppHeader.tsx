/**
 * AppHeader Component
 *
 * One slim, constant header across every org-scoped screen: whose Advent
 * calendar this is on the left, today's date on the right. When the
 * visitor is logged in, the org name becomes a button that opens the
 * `OrgSwitcher` sheet — every other org the account has ever claimed a
 * prize in. Logged out, it stays a plain label: an anonymous visitor has
 * no cross-org identity to switch between.
 *
 * Outside any org-scoped route (`LandingScreen`, reached with no org
 * context — no slug, or a logged-in account with zero/multiple linked
 * orgs), a logged-in account still gets a minimal header: its email and a
 * logout action, so an account stuck with no usable org (e.g. one that
 * never claimed anything) always has a way to sign out and start over,
 * without `LandingScreen` needing its own escape hatch. It and `KontoScreen`
 * share one logout path (`logoutSession`, server revoke via
 * `/session/logout`, #996); if that could not reach the server, a hint below
 * the header says a reload may restore the session. A logged-out visitor
 * with no org context sees no header at all — there's nothing to show them
 * here that `LandingScreen`'s own message doesn't already say.
 *
 * The organization name is fetched separately from the calendar so it
 * never blocks anything: the header renders immediately with the date and
 * fills the name in when it arrives.
 */

import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { ChevronDown } from 'lucide-react'
import { organizationService } from '../../services/organizationService'
import { myOrganizationsService, type MyOrganization } from '../../services/myOrganizationsService'
import { useAuthToken } from '../../hooks/useAuthToken'
import { getOrgSlugFromPath } from '../../utils/getOrgSlugFromPath'
import { replaceOrgSlugInPath } from '../../utils/replaceOrgSlugInPath'
import { OrgSwitcher } from '../OrgSwitcher'
import * as styles from './AppHeader.styles'

/**
 * Renders the app header for the org in the current URL.
 * @returns The header markup, or `null` outside any org-scoped route.
 */
export function AppHeader() {
  const { t, i18n } = useTranslation()
  const location = useLocation()
  const navigate = useNavigate()
  const { accessToken, email, logoutFailed, logout } = useAuthToken()
  const orgSlug = getOrgSlugFromPath(location.pathname)
  const [orgName, setOrgName] = useState<string | null>(null)
  const [switcherOpen, setSwitcherOpen] = useState(false)
  const [organizations, setOrganizations] = useState<MyOrganization[] | null>(null)

  useEffect(() => {
    if (!orgSlug) return

    let cancelled = false
    setOrgName(null)

    organizationService
      .getOrganization(orgSlug)
      .then((organization) => {
        if (!cancelled) setOrgName(organization.name)
      })
      .catch(() => {
        // The name is decorative: an unreachable or unknown org still gets
        // a usable header (and the screen below surfaces the real error).
        if (!cancelled) setOrgName(null)
      })

    return () => {
      cancelled = true
    }
  }, [orgSlug])

  useEffect(() => {
    if (!switcherOpen || !accessToken) return
    let cancelled = false
    myOrganizationsService
      .listMyOrganizations(accessToken)
      .then((result) => {
        if (!cancelled) setOrganizations(result)
      })
      .catch(() => {
        // The switcher is a navigation convenience: a failed lookup just
        // means an empty sheet, not a broken header.
        if (!cancelled) setOrganizations([])
      })
    return () => {
      cancelled = true
    }
  }, [switcherOpen, accessToken])

  const logoutNotice = logoutFailed ? (
    <p role="alert" style={styles.notice}>
      {t('konto.logoutFailedNotice')}
    </p>
  ) : null

  if (!orgSlug) {
    if (!accessToken) return logoutNotice
    return (
      <header style={styles.header}>
        <span style={styles.org}>{email}</span>
        <button type="button" style={styles.logoutLink} onClick={() => void logout()}>
          {t('konto.logoutButton')}
        </button>
      </header>
    )
  }

  const today = new Date().toLocaleDateString(i18n.language, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })

  /**
   * Navigates to the selected org, preserving the current tab, and closes the sheet.
   * @param slug - The org slug that was tapped.
   */
  const handleSelect = (slug: string) => {
    setSwitcherOpen(false)
    navigate(replaceOrgSlugInPath(location.pathname, slug))
  }

  const label = orgName ?? t('header.appName')

  return (
    <>
      <header style={styles.header}>
        {accessToken ? (
          <button
            type="button"
            style={styles.trigger}
            onClick={() => setSwitcherOpen((open) => !open)}
          >
            <span style={styles.org}>{label}</span>
            <ChevronDown size={13} strokeWidth={2.2} aria-hidden="true" style={styles.chevron} />
          </button>
        ) : (
          <span style={styles.org}>{label}</span>
        )}
        <span style={styles.date}>{today}</span>
        {switcherOpen && organizations && (
          <OrgSwitcher
            organizations={organizations}
            activeSlug={orgSlug}
            onSelect={handleSelect}
            onClose={() => setSwitcherOpen(false)}
          />
        )}
      </header>
      {logoutNotice}
    </>
  )
}

export default AppHeader
