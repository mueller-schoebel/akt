/**
 * NotesCell Component Styles
 */

import { createComponentStyles, theme } from '@/shared/styles'

export const styles = createComponentStyles({
  container: {
    width: '100%',
  },
  editableDisplay: {
    cursor: 'pointer',
    display: 'block',
    width: '100%',
    border: 'none',
    font: 'inherit',
    color: 'inherit',
    textAlign: 'left',
    padding: '4px 8px',
    borderRadius: '4px',
    minHeight: '32px',
    backgroundColor: theme.colors.surfaceSubtle,
  },
  placeholderText: {
    color: theme.colors.textPlaceholder,
    fontStyle: 'italic',
  },
})
