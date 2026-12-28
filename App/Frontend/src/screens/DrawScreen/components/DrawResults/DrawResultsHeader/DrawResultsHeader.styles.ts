/**
 * DrawResultsHeader Component Styles
 */

import { createComponentStyles, theme } from '@/shared/styles'

export const styles = createComponentStyles({
  title: {
    margin: 0,
  },
  subtitle: {
    color: theme.colors.textMuted,
  },
  metadataHint: {
    color: theme.colors.statusError,
    fontSize: '13px',
  },
})
