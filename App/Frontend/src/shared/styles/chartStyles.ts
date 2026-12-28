/**
 * Shared recharts styling for the dashboard charts (AT-293) and the Super-Admin
 * draws-per-month chart (#1099).
 *
 * recharts hard-codes light-theme greys for ticks (#666), axis/grid lines
 * (#ccc) and a white tooltip, which are illegible on the dark palette. These
 * props route every chart chrome colour through the theme tokens so the
 * charts follow the active light/dark mode.
 */
import type { CSSProperties } from 'react'
import { theme } from './theme'

const { colors } = theme

/** `tick` prop for XAxis/YAxis: AA-checked secondary text colour. */
export const axisTick = { fill: colors.textSecondary }

/** `stroke` prop for XAxis/YAxis lines. */
export const axisLineStroke = colors.borderDefault

/** `stroke` prop for CartesianGrid lines. */
export const gridStroke = colors.border

/** `contentStyle` prop for Tooltip (replaces recharts' white default). */
export const tooltipContentStyle: CSSProperties = {
  background: colors.surfaceVariant,
  border: `1px solid ${colors.borderDefault}`,
  borderRadius: theme.borderRadius.md,
  color: colors.textPrimary,
}

/** `labelStyle`/`itemStyle` for Tooltip text. */
export const tooltipTextStyle: CSSProperties = { color: colors.textPrimary }

/** `cursor` prop for bar-chart Tooltip hover band. */
export const tooltipCursor = { fill: colors.surfaceMuted, fillOpacity: 0.5 }
