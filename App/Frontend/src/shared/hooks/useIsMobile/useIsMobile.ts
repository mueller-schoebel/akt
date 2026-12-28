import { Grid } from 'antd'

/**
 * Result of the useIsMobile hook.
 */
export interface IsMobileResult {
  /**
   * Whether the current viewport is below the md breakpoint (<768px).
   */
  isMobile: boolean
}

/**
 * Wraps Ant Design's Grid.useBreakpoint() into a simple mobile flag, using
 * AntD's own default breakpoints so custom layout logic stays consistent
 * with what Table/Modal/Grid already use internally.
 * @returns Whether the current viewport is mobile (<768px).
 */
export function useIsMobile(): IsMobileResult {
  const screens = Grid.useBreakpoint()
  return {
    isMobile: !screens.md,
  }
}
