/**
 * LegalFooter Component
 *
 * Persistent Impressum/Datenschutz links (DSGVO-13-01, Art. 13 DSGVO
 * transparency requirement) — rendered inside {@link PageContainer} so
 * every screen carries it, within the scrollable content area above the
 * fixed BottomNav.
 */

import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import * as styles from './LegalFooter.styles'

/**
 * Renders the persistent Impressum/Datenschutz footer links.
 * @returns The footer markup.
 */
export function LegalFooter() {
  const { t } = useTranslation()

  return (
    <footer style={styles.footer}>
      <Link to="/impressum" style={styles.link}>
        {t('legal.impressumLink')}
      </Link>
      <span style={styles.separator}>·</span>
      <Link to="/datenschutz" style={styles.link}>
        {t('legal.datenschutzLink')}
      </Link>
    </footer>
  )
}

export default LegalFooter
