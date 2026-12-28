/**
 * AuthFormContainer Component Styles
 */

import { createComponentStyles, theme } from '@/shared/styles'

export const styles = createComponentStyles({
  container: {
    width: '100%',
  },
  title: {
    marginBottom: '8px',
  },
  switchLinkContainer: {
    textAlign: 'center' as const,
    paddingTop: '24px',
    borderTop: `1px solid ${theme.colors.borderSubtle}`,
  },
})
