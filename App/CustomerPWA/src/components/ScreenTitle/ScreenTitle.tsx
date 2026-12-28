/**
 * ScreenTitle Component
 *
 * The left-aligned `<h1>` at the top of a screen. Replaces `PageHeader`,
 * which wrapped the same heading in a centered 56x56 emoji icon badge on
 * every one of the six screens — the single strongest "generated UI" tell
 * in the old design.
 *
 * The heading itself stays: it is each screen's accessible landmark and
 * `App.test.tsx` locates three screens by `getByRole('heading')`.
 */

import * as styles from './ScreenTitle.styles'

/** Props for {@link ScreenTitle}. */
export interface ScreenTitleProps {
  title: string
  subtitle?: string
}

/**
 * Renders a screen's heading and optional supporting line.
 * @param props - Component props.
 * @param props.title - The screen title.
 * @param props.subtitle - Optional supporting text under the title.
 * @returns The screen title markup.
 */
export function ScreenTitle({ title, subtitle }: ScreenTitleProps) {
  return (
    <div style={styles.wrapper}>
      <h1 style={styles.title}>{title}</h1>
      {subtitle && <p style={styles.subtitle}>{subtitle}</p>}
    </div>
  )
}

export default ScreenTitle
