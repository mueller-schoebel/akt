/**
 * DrawResultsFilters Component Styles
 */

import { createComponentStyles, theme } from '@/shared/styles'

export const styles = createComponentStyles({
  filterSpace: {
    width: '100%',
  },
  filterLabel: {
    fontWeight: 500,
  },
  filterSelect: {
    width: '100%',
  },
  resultCountContainer: {
    padding: '8px 12px',
    background: theme.colors.surfaceMuted,
    borderRadius: '4px',
    textAlign: 'center' as const,
  },
})
