/**
 * Global Application Styles
 *
 * CSS reset and global styles injected into the document
 */

import { theme } from '../theme'
import { buildColorVarsCss } from '../tokens'

/**
 * Global application styles object
 * Replaces content from App.css and index.css
 */
export const globalStyles = {
  /**
   * Reset styles applied to all elements
   */
  reset: {
    margin: 0,
    padding: 0,
    boxSizing: 'border-box' as const,
  },

  /**
   * Body/Root element styles
   */
  body: {
    margin: 0,
    padding: 0,
    fontFamily: theme.typography.fontFamily,
    fontSize: `${theme.typography.fontSize}px`,
    color: theme.colors.textPrimary,
    backgroundColor: theme.colors.background,
    WebkitFontSmoothing: 'antialiased' as const,
    MozOsxFontSmoothing: 'grayscale' as const,
  },

  /**
   * Root container styles
   */
  root: {
    minHeight: '100vh',
  },

  /**
   * Default text selection color
   */
  selection: {
    backgroundColor: theme.colors.primary,
    color: theme.colors.textOnDark,
  },
} as const

/**
 * Inject global CSS styles into the document
 * Call this in main.tsx or at application startup
 * @example
 *   import { injectGlobalStyles } from '@/shared/styles'
 *   injectGlobalStyles()
 */
export function injectGlobalStyles(): void {
  // Create style element
  const style = document.createElement('style')
  style.id = 'global-styles'

  const css = `
    ${buildColorVarsCss()}

    /* Global Reset */
    * {
      margin: 0;
      padding: 0;
      box-sizing: border-box;
    }

    /* Body Styles */
    body {
      margin: 0;
      font-family: ${theme.typography.fontFamily};
      font-size: ${theme.typography.fontSize}px;
      color: ${theme.colors.textPrimary};
      background-color: ${theme.colors.background};
      -webkit-font-smoothing: antialiased;
      -moz-osx-font-smoothing: grayscale;
    }

    /* Headings use the CI kit's display face; body text stays on Inter */
    h1, h2, h3, h4, h5, h6,
    .ant-typography h1, .ant-typography h2, .ant-typography h3,
    .ant-typography h4, .ant-typography h5,
    h1.ant-typography, h2.ant-typography, h3.ant-typography,
    h4.ant-typography, h5.ant-typography, h6.ant-typography,
    .ant-typography-title {
      font-family: ${theme.typography.fontFamilyHeading};
    }

    /* Root Container */
    #root {
      min-height: 100vh;
    }

    /* Text Selection */
    ::selection {
      background-color: ${theme.colors.primary};
      color: ${theme.colors.textOnDark};
    }

    /* Themed narrow scrollbar (AT-236) — Firefox/standards */
    * {
      scrollbar-width: thin;
      scrollbar-color: ${theme.colors.scrollbarThumb} ${theme.colors.scrollbarTrack};
    }

    /* Themed narrow scrollbar (AT-236) — Webkit/Blink */
    ::-webkit-scrollbar {
      width: 8px;
      height: 8px;
    }

    ::-webkit-scrollbar-track {
      background: ${theme.colors.scrollbarTrack};
    }

    ::-webkit-scrollbar-thumb {
      background: ${theme.colors.scrollbarThumb};
      border-radius: ${theme.borderRadius.sm}px;
    }

    ::-webkit-scrollbar-thumb:hover {
      background: ${theme.colors.scrollbarThumbHover};
    }
  `

  style.textContent = css
  document.head.appendChild(style)
}
