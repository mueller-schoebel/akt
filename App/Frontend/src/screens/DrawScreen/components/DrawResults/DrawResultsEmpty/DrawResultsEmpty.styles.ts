/**
 * DrawResultsEmpty Component Styles
 */

import { createComponentStyles, theme } from '@/shared/styles'

export const styles = createComponentStyles({
  container: {
    width: '100%',
    textAlign: 'center' as const,
    padding: '40px',
  },
  icon: {
    fontSize: '64px',
    color: theme.colors.statusInfo,
  },
  metadataHint: {
    color: theme.colors.statusError,
    fontSize: '13px',
  },
})
