/**
 * WinningNumbersRenderer Component Styles
 */

import { createComponentStyles, theme } from '@/shared/styles'

export const styles = createComponentStyles({
  container: {
    cursor: 'pointer',
  },
  tagButton: {
    background: 'none',
    border: 'none',
    padding: 0,
    font: 'inherit',
    cursor: 'pointer',
  },
  addTag: {
    borderStyle: 'dashed',
    cursor: 'pointer',
    background: theme.colors.surfaceSubtle,
  },
  input: {
    width: 100,
  },
})
