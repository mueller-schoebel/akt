/**
 * YearSelector Component Styles
 */

import { createComponentStyles, theme } from '@/shared/styles'

export const styles = createComponentStyles({
  calendarIcon: {
    color: theme.colors.textOnDark,
    fontSize: '16px',
  },
  label: {
    color: theme.colors.textOnDark,
    fontWeight: 500,
  },
  select: {
    minWidth: '100px',
  },
})
