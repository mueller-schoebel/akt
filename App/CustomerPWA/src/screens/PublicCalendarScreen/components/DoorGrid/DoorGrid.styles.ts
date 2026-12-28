/**
 * DoorGrid Component Styles
 *
 * Four door states that are distinguishable without reading any text:
 * closed (raised paper, fold edge), today (fir fill, brass hairline),
 * opened (recessed into the sheet), and won (opened plus a brass dot).
 */

import type { CSSProperties } from 'react'
import { borderRadius, colors, elevation, spacing, typography } from '../../../../shared/styles/tokens'

export const grid: CSSProperties = {
  display: 'grid',
  gridTemplateColumns: 'repeat(4, 1fr)',
  // Every row's spans sum to four columns (see doorLayout.ts), so plain row
  // flow tiles perfectly. `dense` is deliberately NOT used: it reorders
  // days to fill holes, and a calendar that shows 12 before 11 is broken.
  gridAutoRows: 'minmax(76px, auto)',
  gap: spacing.sm - 1,
  marginBottom: spacing.lg,
}

const tileBase: CSSProperties = {
  position: 'relative',
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'flex-start',
  justifyContent: 'flex-start',
  gap: 2,
  overflow: 'hidden',
  padding: `${spacing.xs + 2}px ${spacing.sm}px`,
  borderRadius: borderRadius.md,
  fontFamily: typography.fontFamilyDisplay,
  fontVariationSettings: '"opsz" 40',
  fontSize: 19,
  fontWeight: typography.fontWeightMedium,
  lineHeight: 1.1,
  textAlign: 'left',
  cursor: 'pointer',
}

/** Closed: raised paper. Not greyed out — "not yet" is not an error. */
export const tileClosed: CSSProperties = {
  ...tileBase,
  background: colors.surface,
  color: colors.textSecondary,
  border: `1px solid ${colors.border}`,
  boxShadow: elevation.raised,
  cursor: 'default',
}

/** Today: the only door that lifts off the sheet. */
export const tileToday: CSSProperties = {
  ...tileBase,
  background: colors.primary,
  color: colors.textOnPrimary,
  border: `1px solid ${colors.primaryDark}`,
  boxShadow: `0 0 0 1.5px ${colors.win}, ${elevation.raisedStrong}`,
  fontWeight: typography.fontWeightStrong,
}

/** Opened: pressed into the sheet, showing a sliver of what was behind it. */
export const tileOpened: CSSProperties = {
  ...tileBase,
  background: colors.surfaceVariant,
  color: colors.primaryDark,
  border: `1px solid ${colors.border}`,
  boxShadow: elevation.recessed,
}

/** The crease down a closed door's hinge edge. */
export const foldEdge: CSSProperties = {
  position: 'absolute',
  left: 0,
  top: 0,
  bottom: 0,
  width: 7,
  background: elevation.foldEdge,
  borderRight: `1px dashed rgba(14, 31, 31, 0.15)`,
  pointerEvents: 'none',
}

/** The same crease on today's fir-filled door. */
export const foldEdgeToday: CSSProperties = {
  ...foldEdge,
  width: 9,
  background: elevation.foldEdgeOnPrimary,
  borderRight: `1px dashed rgba(250, 246, 238, 0.22)`,
}

/** A single brass dot — the whole win celebration, at tile scale. */
export const winMarker: CSSProperties = {
  position: 'absolute',
  top: 6,
  right: 6,
  width: 9,
  height: 9,
  borderRadius: '50%',
  background: colors.win,
  boxShadow: `0 0 0 2px ${colors.surfaceVariant}`,
}

export const contentSliver: CSSProperties = {
  fontFamily: typography.fontFamily,
  fontSize: 10.5,
  fontWeight: typography.fontWeightMedium,
  lineHeight: 1.25,
  color: colors.textSecondary,
  display: '-webkit-box',
  WebkitLineClamp: 2,
  WebkitBoxOrient: 'vertical',
  overflow: 'hidden',
}

export const doorEmpty: CSSProperties = {
  color: colors.textSecondary,
  fontSize: typography.fontSize,
}

export const prizeList: CSSProperties = {
  listStyle: 'none',
  padding: 0,
  margin: 0,
  display: 'flex',
  flexDirection: 'column',
  gap: spacing.sm,
}

export const prizeItem: CSSProperties = {
  fontSize: typography.fontSize,
  color: colors.textPrimary,
  lineHeight: 1.5,
  paddingBottom: spacing.sm,
  borderBottom: `1px solid ${colors.border}`,
}

export const prizeItemWatched: CSSProperties = {
  ...prizeItem,
  fontWeight: typography.fontWeightMedium,
  background: colors.surfaceVariant,
  border: `1px solid ${colors.win}`,
  borderRadius: borderRadius.md,
  padding: spacing.sm,
}

export const prizeName: CSSProperties = {
  fontFamily: typography.fontFamilyDisplay,
  fontVariationSettings: '"opsz" 24',
  fontSize: typography.fontSizeHeading3,
  fontWeight: typography.fontWeightStrong,
  color: colors.primaryDark,
  display: 'block',
}

export const prizeMeta: CSSProperties = {
  display: 'block',
  color: colors.textSecondary,
  fontSize: typography.fontSizeSmall,
}

export const winningNumber: CSSProperties = {
  fontVariantNumeric: 'tabular-nums',
  fontWeight: typography.fontWeightStrong,
  color: colors.textPrimary,
}

/** Inline brass dot marking a watched winning number inside the modal. */
export const winDot: CSSProperties = {
  display: 'inline-block',
  width: 8,
  height: 8,
  borderRadius: '50%',
  background: colors.win,
  marginLeft: spacing.xs + 2,
  verticalAlign: 'middle',
}
