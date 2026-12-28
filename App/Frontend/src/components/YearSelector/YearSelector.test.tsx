import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import YearSelector from './YearSelector'
import { useYear } from '@shared/context'
import { useIsMobile } from '@shared/hooks'

vi.mock('@shared/context', () => ({ useYear: vi.fn() }))
vi.mock('@shared/hooks', () => ({ useIsMobile: vi.fn() }))

const mockUseYear = vi.mocked(useYear)
const mockUseIsMobile = vi.mocked(useIsMobile)

describe('YearSelector', () => {
  beforeEach(() => {
    mockUseYear.mockReturnValue({
      currentYear: 2026,
      setYear: vi.fn(),
      isLoading: false,
    } as ReturnType<typeof useYear>)
  })

  it('hides the label on mobile by default', () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    render(<YearSelector />)
    expect(screen.queryByText('Jahr:')).not.toBeInTheDocument()
  })

  it('shows the label on mobile when showLabel is true', () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    render(<YearSelector showLabel />)
    expect(screen.getByText('Jahr:')).toBeInTheDocument()
  })

  it('shows the label on desktop regardless of showLabel', () => {
    mockUseIsMobile.mockReturnValue({ isMobile: false, isTablet: false })
    render(<YearSelector />)
    expect(screen.getByText('Jahr:')).toBeInTheDocument()
  })

  it('gives the year select an accessible name even when the label is hidden (AT-350)', () => {
    mockUseIsMobile.mockReturnValue({ isMobile: true, isTablet: false })
    render(<YearSelector />)
    expect(screen.getByRole('combobox', { name: 'Jahr' })).toBeInTheDocument()
  })
})
