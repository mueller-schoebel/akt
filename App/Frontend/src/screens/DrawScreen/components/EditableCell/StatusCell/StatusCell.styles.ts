/**
 * StatusCell Component Styles
 */

import { createComponentStyles, theme } from '@/shared/styles'

export const styles = createComponentStyles({
  select: {
    width: '100%',
  },
  iconOpen: {
    color: theme.colors.statusInfo,
  },
  iconSuccess: {
    color: theme.colors.statusSuccess,
  },
  iconProblem: {
    color: theme.colors.statusError,
  },
})
