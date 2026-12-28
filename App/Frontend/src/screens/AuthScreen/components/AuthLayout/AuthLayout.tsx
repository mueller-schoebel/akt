import type { ReactNode } from 'react'
import { Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { getEnvConfig } from '@shared/utils'
import { ThemeToggle } from '@shared/components/ThemeToggle'
import { useIsMobile } from '@shared/hooks'
import * as styles from './AuthLayout.styles'
import { theme } from '@shared/styles'

const { Title, Text } = Typography

interface AuthLayoutProps {
  /**
   * The form content to display in the right column
   */
  children: ReactNode
  /**
   * Custom branding content for the left column (defaults to "Adventskalender Tombola")
   */
  brandingContent?: ReactNode
}

/**
 * AuthLayout Component - Two-column auth form layout
 *
 * Provides layout for authentication forms (login, register).
 * The branding column carries a ThemeToggle so the colour theme can be chosen before login.
 * Left column contains branding, right column contains form content.
 * Collapses to a single stacked column below the md breakpoint.
 * @param root0 - Component props
 * @param root0.children - The form content to display in the right column
 * @param root0.brandingContent - Custom branding content for the left column (defaults to "Adventskalender Tombola")
 * @returns Layout container with left branding column and right form column
 */
export function AuthLayout({ children, brandingContent }: AuthLayoutProps) {
  const { t } = useTranslation('shared')
  const { isMobile } = useIsMobile()
  const defaultBranding = (
    <div style={styles.brandingContent}>
      <img src="/logo-mark-light.svg" alt="" style={styles.brandingLogo} />
      <Title level={1} style={styles.brandingTitle(isMobile)}>
        {t('common.brand_name_line1')}
      </Title>
      <Title level={2} style={styles.brandingSubtitle}>
        {t('common.brand_name_line2')}
      </Title>
      {/* eslint-disable-next-line i18next/no-literal-string -- version prefix, not user-facing vocabulary */}
      <Text style={{ color: theme.colors.textOnDarkMuted, marginTop: '20px', display: 'block' }}>
        v{getEnvConfig().appVersion}
      </Text>
    </div>
  )

  return (
    <div style={styles.container(isMobile)}>
      <div style={styles.gridWrapper(isMobile)}>
        {/* Left Side - Branding */}
        <div style={styles.brandingColumn(isMobile)}>
          {/* Theme choice before login (AT-293); sits on the navy branding panel so the on-dark icon stays legible */}
          <div style={styles.themeToggleSlot}>
            <ThemeToggle />
          </div>
          {brandingContent || defaultBranding}
        </div>

        {/* Right Side - Form */}
        <div style={styles.formColumn(isMobile)}>{children}</div>
      </div>
    </div>
  )
}
