/**
 * BlockList Component Styles
 *
 * Colocated styles for the BlockList component.
 */

import { theme } from '@shared/styles'

/**
 * Folder icon color in the block name column (antd's default link blue —
 * deliberately not the app's primary design token, which is a different
 * shade; kept as-is to preserve the existing look).
 */
export const folderIcon = {
  color: theme.colors.statusInfo,
} as const
