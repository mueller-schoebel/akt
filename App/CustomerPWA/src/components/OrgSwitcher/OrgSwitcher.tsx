/**
 * OrgSwitcher Component
 *
 * A sheet, opened from `AppHeader`, listing every org the calling account
 * has ever claimed a prize in (Task 1's `list_my_organizations`). Selecting
 * a row navigates to that org's `/kunde/<slug>` context, preserving the
 * current tab via `replaceOrgSlugInPath`. There is no manual "join an org"
 * action here — a new org only appears once its first claim exists.
 */

import { useEffect } from 'react'
import { createPortal } from 'react-dom'
import { useTranslation } from 'react-i18next'
import { Check } from 'lucide-react'
import type { MyOrganization } from '../../services/myOrganizationsService'
import * as styles from './OrgSwitcher.styles'

/** Props for {@link OrgSwitcher}. */
export interface OrgSwitcherProps {
  organizations: MyOrganization[]
  activeSlug: string
  onSelect: (slug: string) => void
  onClose: () => void
}

/**
 * Renders the org-switcher sheet and its dismissable backdrop.
 * @param props - Component props.
 * @param props.organizations - The account's linked orgs.
 * @param props.activeSlug - The org slug currently shown in the app.
 * @param props.onSelect - Called with the tapped org's slug.
 * @param props.onClose - Called when the sheet should close.
 * @returns The org-switcher markup.
 */
export function OrgSwitcher({ organizations, activeSlug, onSelect, onClose }: OrgSwitcherProps) {
  const { t } = useTranslation()

  useEffect(() => {
    /**
     * Closes the sheet when Escape is pressed.
     * @param event - The keydown event.
     */
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  // Portaled to document.body: AppHeader's `position: sticky` creates its
  // own stacking context, which would otherwise trap the backdrop/sheet
  // below BottomNav despite their higher z-index (see OrgSwitcher.styles.ts).
  return createPortal(
    <>
      <div
        data-testid="org-switcher-backdrop"
        style={styles.backdrop}
        onClick={onClose}
        aria-hidden="true"
      />
      <div role="menu" aria-label={t('orgSwitcher.label')} style={styles.sheet}>
        <div style={styles.label}>{t('orgSwitcher.label')}</div>
        {organizations.map((org) => {
          const isActive = org.slug === activeSlug
          return (
            <button
              key={org.slug}
              type="button"
              role="menuitem"
              style={isActive ? styles.rowActive : styles.row}
              onClick={() => onSelect(org.slug)}
            >
              <span style={isActive ? styles.badgeActive : styles.badge}>
                {org.name.slice(0, 2).toUpperCase()}
              </span>
              <span style={styles.rowText}>
                <span style={isActive ? styles.rowNameActive : styles.rowName}>{org.name}</span>
                <br />
                <span style={styles.rowMeta}>
                  {t('orgSwitcher.claimCount', { count: org.claimCount })}
                </span>
              </span>
              {isActive && (
                <Check size={14} strokeWidth={2.4} aria-hidden="true" style={styles.check} />
              )}
            </button>
          )
        })}
        <div style={styles.hint}>{t('orgSwitcher.hint')}</div>
      </div>
    </>,
    document.body
  )
}

export default OrgSwitcher
