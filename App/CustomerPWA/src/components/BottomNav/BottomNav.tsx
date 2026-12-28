/**
 * BottomNav Component
 *
 * Persistent bottom tab bar shown on every org-scoped screen, mapped onto
 * this app's actual destinations: the calendar, the prize list, and account.
 *
 * Icons are Lucide line glyphs, not emoji. The account tab in particular
 * used to be a key (🔑), which says "sign in", not "account".
 */

import { useLocation, Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { CalendarDays, Gift, User } from 'lucide-react'
import { getOrgSlugFromPath } from '../../utils/getOrgSlugFromPath'
import * as styles from './BottomNav.styles'

/**
 * Renders the bottom tab bar for the org in the current URL.
 * @returns The bottom nav markup, or `null` outside any org-scoped route.
 */
export function BottomNav() {
  const { t } = useTranslation()
  const location = useLocation()
  const orgSlug = getOrgSlugFromPath(location.pathname)

  if (!orgSlug) return null

  const tabs = [
    { path: `/kunde/${orgSlug}`, label: t('nav.calendar'), Icon: CalendarDays },
    { path: `/kunde/${orgSlug}/meine-preise`, label: t('nav.myPrizes'), Icon: Gift },
    { path: `/kunde/${orgSlug}/konto`, label: t('nav.account'), Icon: User },
  ]

  return (
    <nav style={styles.nav} aria-label={t('nav.label')}>
      {tabs.map(({ path, label, Icon }) => {
        const isActive = location.pathname === path
        return (
          <Link
            key={path}
            to={path}
            style={isActive ? styles.tabActive : styles.tab}
            aria-current={isActive ? 'page' : undefined}
          >
            <Icon size={21} strokeWidth={isActive ? 2.2 : 1.8} aria-hidden="true" />
            {label}
          </Link>
        )
      })}
    </nav>
  )
}

export default BottomNav
