import { lazy, Suspense } from 'react'
import { Spin, Typography, Space } from 'antd'
import { useTranslation } from 'react-i18next'
import { useAuth } from '@shared/hooks'
// Imported from its own module rather than the `@screens` barrel: importing
// through the barrel (src/screens/index.ts) statically re-exports every
// screen, which pulls all of them back into this chunk and defeats the
// code-split screens in ./lazyScreens (Rollup's INEFFECTIVE_DYNAMIC_IMPORT
// warning).
import { AuthScreen } from '@screens/AuthScreen'
import * as styles from './App.styles'

const { Text } = Typography

// Everything only an authenticated principal sees (header, tabs, drawer, footer, ...)
// is loaded on demand, so the login page's initial bundle stays small (AT-229).
const AuthenticatedShell = lazy(() =>
  import('./AuthenticatedShell').then((m) => ({ default: m.AuthenticatedShell }))
)

/**
 * Centered spinner, optionally with a caption.
 * @param props - Component props.
 * @param props.caption - Optional text under the spinner.
 * @returns The loading placeholder.
 */
function LoadingPlaceholder({ caption }: { caption?: string }) {
  return (
    <div style={styles.loadingContainer}>
      <Space orientation="vertical" align="center" size="large">
        <Spin size="large" />
        {caption && (
          <Text type="secondary" style={styles.loadingText}>
            {caption}
          </Text>
        )}
      </Space>
    </div>
  )
}

/**
 * Renders the main application content based on authentication state
 * @returns The auth screen, a loading state, or the lazily loaded authenticated shell
 */
export function MainContent() {
  const { t } = useTranslation('shared')
  const { isAuthenticated, isLoading } = useAuth()

  if (isLoading) {
    return <LoadingPlaceholder caption={t('common.loading')} />
  }

  if (!isAuthenticated) {
    return <AuthScreen />
  }

  return (
    <Suspense fallback={<LoadingPlaceholder />}>
      <AuthenticatedShell />
    </Suspense>
  )
}
export default MainContent
