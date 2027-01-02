import { Space, Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { getEnvConfig } from '@shared/utils'
import * as styles from './AppHeaderBrand.styles'
import { theme } from '@shared/styles'

const { Title, Text } = Typography

interface AppHeaderBrandProps {
  showVersion: boolean
  /** Smaller logo and title for narrow viewports. */
  compact?: boolean
  /** Whether to show the app title next to the logo; narrow phones have no room for it. */
  showTitle?: boolean
}

/**
 * Logo mark, app title and (optionally) version tag shown at the left of the app header.
 * @param props - Component props.
 * @param props.showVersion - Whether to render the version tag (hidden on mobile).
 * @param props.compact - Whether to use the smaller mobile logo and title.
 * @param props.showTitle - Whether to show the title; without it the logo carries the app name.
 * @returns The header brand block.
 */
export function AppHeaderBrand({
  showVersion,
  compact = false,
  showTitle = true,
}: AppHeaderBrandProps) {
  const { t } = useTranslation('shared')
  return (
    <div style={styles.headerBrandColumn}>
      <Space align="center" size={compact ? 'small' : 'middle'}>
        <img
          src="/logo-mark-header-light.svg"
          alt={showTitle ? t('common.company_name') : t('common.app_title')}
          style={compact ? styles.headerLogoMobile : styles.headerLogo}
        />
        {showTitle && (
          <div style={styles.headerTitleBlock}>
            <Title
              level={3}
              style={
                compact
                  ? { ...styles.headerTitle, fontSize: 14, whiteSpace: 'nowrap' }
                  : styles.headerTitle
              }
            >
              {t('common.app_title')}
              {showVersion && (
                // eslint-disable-next-line i18next/no-literal-string -- version prefix, not user-facing vocabulary
                <Text style={{ color: theme.colors.textOnDarkMuted, fontSize: '14px', marginLeft: 8 }}>
                  v{getEnvConfig().appVersion}
                </Text>
              )}
            </Title>
            {showVersion && <Text style={styles.headerCompany}>{t('common.company_name')}</Text>}
          </div>
        )}
      </Space>
    </div>
  )
}

export default AppHeaderBrand
