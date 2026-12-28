/**
 * ProfileCard Component
 *
 * Renders the top account overview card with user identity (initials, name, email)
 * and an immediate logout action.
 */

import { useTranslation } from 'react-i18next'
import { User, LogOut } from 'lucide-react'
import { Card, Button } from '../../../../components'
import * as styles from './ProfileCard.styles'

/** Props for {@link ProfileCard}. */
export interface ProfileCardProps {
  /** User's first name if entered. */
  firstName?: string
  /** User's last name if entered. */
  lastName?: string
  /** Authenticated account's email address if known. */
  email?: string | null
  /** Callback to log out the user. */
  onLogout: () => void
}

/**
 * Renders a user overview card in the Konto screen.
 * @param props - Component props.
 * @param props.firstName - User's first name if entered.
 * @param props.lastName - User's last name if entered.
 * @param props.email - Authenticated account's email address if known.
 * @param props.onLogout - Callback to log out the user.
 * @returns The profile card markup.
 */
export function ProfileCard({
  firstName,
  lastName,
  email,
  onLogout,
}: ProfileCardProps) {
  const { t } = useTranslation()

  const fullName = [firstName, lastName].filter(Boolean).join(' ')
  const initials =
    firstName && lastName
      ? `${firstName[0]}${lastName[0]}`.toUpperCase()
      : firstName
        ? firstName[0].toUpperCase()
        : null

  return (
    <Card style={styles.profileCard}>
      <div style={styles.profileInfo}>
        <div style={styles.avatar}>
          {initials ? initials : <User size={22} strokeWidth={2} aria-hidden="true" />}
        </div>
        <div style={styles.profileDetails}>
          <span style={styles.profileName}>
            {fullName || email || t('konto.profileTitle')}
          </span>
          {fullName && email ? (
            <span style={styles.profileSub}>{email}</span>
          ) : (
            <span style={styles.profileBadge}>
              <span style={styles.statusDot} />
              {t('konto.statusBadge')}
            </span>
          )}
        </div>
      </div>
      <Button
        variant="secondary"
        onClick={onLogout}
        style={styles.profileLogoutButton}
      >
        <LogOut size={15} strokeWidth={2} aria-hidden="true" />
        {t('konto.logoutButton')}
      </Button>
    </Card>
  )
}

export default ProfileCard
