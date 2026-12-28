/**
 * DeliveryMethodSelect Component Styles
 */

import { createComponentStyles, theme } from '@/shared/styles'

export const styles = createComponentStyles({
  select: {
    width: '100%',
  },
  divider: {
    borderTop: `1px solid ${theme.colors.borderDefault}`,
  },
  customOption: {
    padding: '8px 12px',
    cursor: 'pointer',
    color: theme.colors.statusInfo,
    backgroundColor: theme.colors.surfaceInfo,
    fontWeight: 500,
  },
})
