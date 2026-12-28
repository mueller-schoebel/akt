/**
 * Card Component
 *
 * A bordered, rounded surface for grouping related content (a prize
 * assignment, a calendar door, a form). Shared across screens so cards
 * look identical everywhere.
 */

import type { ReactNode, CSSProperties } from 'react'
import * as styles from './Card.styles'

/** Props for {@link Card}. */
export interface CardProps {
  children: ReactNode
  style?: CSSProperties
  className?: string
}

/**
 * Renders a bordered, rounded content card.
 * @param props - Component props.
 * @param props.children - The card's content.
 * @param props.style - Optional style overrides merged onto the card's base style.
 * @param props.className - Optional extra class name(s), e.g. for a CSS-only animation.
 * @returns The card markup.
 */
export function Card({ children, style, className }: CardProps) {
  return (
    <div className={className} style={{ ...styles.card, ...style }}>
      {children}
    </div>
  )
}

export default Card
