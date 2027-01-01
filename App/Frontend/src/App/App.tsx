import { App as AntApp } from 'antd'
import { AppProvider } from '@shared/context/AppContext'
import { AuthProvider } from '@shared/context'
import { ErrorBoundary } from '@shared/components/ErrorBoundary'
import { MainContent } from './MainContent'
import { EnvironmentBanner } from './EnvironmentBanner'
import { UpdatePrompt } from '@shared/components/UpdatePrompt'

/**
 * App - Root component that sets up authentication, year context, and app layout.
 *
 * Configures the Ant Design application wrapper, authentication provider,
 * and global app state context.
 * @returns React element rendering the complete application
 */
function App() {
  return (
    <ErrorBoundary>
      <AntApp>
        <AuthProvider>
          <AppProvider>
            <EnvironmentBanner />
            <MainContent />
            <UpdatePrompt />
          </AppProvider>
        </AuthProvider>
      </AntApp>
    </ErrorBoundary>
  )
}

export default App
