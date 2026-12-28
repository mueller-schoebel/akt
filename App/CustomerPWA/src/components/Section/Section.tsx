/**
 * Section Component
 *
 * A labelled block of one concern (the watchlist, contact details,
 * notification settings). It used to wrap its content in a {@link Card}
 * under a spaced-out uppercase eyebrow — so every block on every screen
 * arrived as an identical white box, which flattened the hierarchy and read
 * as a SaaS settings page.
 *
 * Now the label is sentence-case type over a hairline rule, and the content
 * sits directly on the paper. A surface is reserved for things that really
 * are objects: a door, a ticket, a prize.
 */

import type { ReactNode } from 'react'
import * as styles from './Section.styles'

/** Props for {@link Section}. */
export interface SectionProps {
  label: string
  children: ReactNode
}

/**
 * Renders a labelled content section.
 * @param props - Component props.
 * @param props.label - The section's label.
 * @param props.children - The section's content.
 * @returns The section markup.
 */
export function Section({ label, children }: SectionProps) {
  return (
    <section style={styles.section}>
      <h2 style={styles.label}>{label}</h2>
      {children}
    </section>
  )
}

export default Section
