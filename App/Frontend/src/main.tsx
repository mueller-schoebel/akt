import { startTransition, StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ConfigProvider } from 'antd'
import deDE from 'antd/locale/de_DE'
import enUS from 'antd/locale/en_US'
import './fonts.css'
import './index.css'
import App from './App/App.tsx'
import { injectGlobalStyles } from './shared/styles'
import { ThemeProvider } from './shared/context/ThemeContext'
import i18n from './shared/i18n/i18n'

// Inject global application styles (replaces App.css and index.css)
injectGlobalStyles()

// Map i18next language codes to Ant Design locales
/**
 * Maps i18next language codes to Ant Design locale objects.
 * @param lang - The language code (e.g., 'de', 'en')
 * @returns The corresponding Ant Design locale object
 */
const getAntDesignLocale = (lang: string) => {
  return lang === 'de' ? deDE : enUS
}

// Store root reference to avoid re-creating root on language change
let root: ReturnType<typeof createRoot> | null = null

/**
 * Builds the application tree for the current i18next language.
 * @returns The root element
 */
const app = () => (
  <StrictMode>
    <ConfigProvider locale={getAntDesignLocale(i18n.language)}>
      {/* ThemeProvider adds the light/dark Ant Design theme (AT-292) */}
      <ThemeProvider>
        <App />
      </ThemeProvider>
    </ConfigProvider>
  </StrictMode>
)

/**
 * Renders the application with the current i18next language.
 */
function renderApp() {
  if (root) {
    // Language change: update at once, together with the translated texts.
    root.render(app())
    return
  }

  const rootElement = document.getElementById('root')
  if (!rootElement) {
    console.error('Root element not found in DOM')
    return
  }
  const newRoot = createRoot(rootElement)
  root = newRoot
  // The first render runs as a transition: small slices instead of one long task (#64).
  startTransition(() => newRoot.render(app()))
}

// Initialize and render app when i18next is ready
// Use a callback to wait for i18n initialization, with immediate fallback
if (i18n.isInitialized) {
  renderApp()
} else {
  i18n.on('initialized', () => {
    renderApp()
  })

  // Safety timeout: render after 100ms even if initialized event doesn't fire
  setTimeout(() => {
    if (!root) {
      console.warn('i18n initialization took too long, rendering anyway')
      renderApp()
    }
  }, 100)
}

// Handle language changes to update Ant Design locale
i18n.on('languageChanged', () => {
  renderApp()
})
