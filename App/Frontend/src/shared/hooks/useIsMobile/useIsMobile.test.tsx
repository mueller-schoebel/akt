import { describe, it, expect, vi } from 'vitest'
import { renderHook } from '@testing-library/react'
import { Grid } from 'antd'
import { useIsMobile } from './useIsMobile'

vi.mock('antd', async (importOriginal) => {
  const actual = await importOriginal<typeof import('antd')>()
  return {
    ...actual,
    Grid: { ...actual.Grid, useBreakpoint: vi.fn() },
  }
})

const mockUseBreakpoint = vi.mocked(Grid.useBreakpoint)

describe('useIsMobile', () => {
  it('reports mobile when the md breakpoint does not match', () => {
    mockUseBreakpoint.mockReturnValue({
      xs: true,
      sm: true,
      md: false,
      lg: false,
      xl: false,
      xxl: false,
    })
    const { result } = renderHook(() => useIsMobile())
    expect(result.current).toEqual({ isMobile: true })
  })

  it('reports non-mobile once md matches', () => {
    mockUseBreakpoint.mockReturnValue({
      xs: true,
      sm: true,
      md: true,
      lg: false,
      xl: false,
      xxl: false,
    })
    const { result } = renderHook(() => useIsMobile())
    expect(result.current).toEqual({ isMobile: false })
  })
})
