/**
 * PageContainer Component
 *
 * Shared page shell for every Customer PWA screen: a mobile-first,
 * centered column on the token-file background. Replaces bare `<main>`
 * so every screen shares the same background/padding rhythm.
 */

import type { ReactNode } from 'react'
import { LegalFooter } from '../LegalFooter'
import * as styles from './PageContainer.styles'

/** Props for {@link PageContainer}. */
export interface PageContainerProps {
  children: ReactNode
}

/**
 * Renders the shared page shell (background, max-width, padding) around a screen's content.
 * @param props - Component props.
 * @param props.children - The screen's content.
 * @returns The page container markup.
 */
export function PageContainer({ children }: PageContainerProps) {
  return (
    <main style={styles.page}>
      <div style={styles.content}>
        {children}
        <LegalFooter />
      </div>
    </main>
  )
}

export default PageContainer
