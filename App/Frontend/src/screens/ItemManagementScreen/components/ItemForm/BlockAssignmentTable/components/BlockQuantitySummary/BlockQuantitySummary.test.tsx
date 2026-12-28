/**
 * BlockQuantitySummary.test.tsx
 * Tests for BlockQuantitySummary component
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { BlockQuantitySummary } from './BlockQuantitySummary'

describe('BlockQuantitySummary', () => {
  it('shows total, assigned and available quantities without a warning', () => {
    render(<BlockQuantitySummary total={10} assigned={4} />)

    expect(screen.getByText(/Gesamt: 10/)).toBeInTheDocument()
    expect(screen.getByText(/Zugeordnet: 4/)).toBeInTheDocument()
    expect(screen.getByText('Verfügbar: 6')).toBeInTheDocument()
    expect(screen.queryByText(/überschreiten/)).not.toBeInTheDocument()
  })

  it('warns when more is assigned than available', () => {
    render(<BlockQuantitySummary total={5} assigned={8} />)

    expect(screen.getByText('Verfügbar: -3')).toBeInTheDocument()
    expect(screen.getByText(/Zuordnungen überschreiten/)).toBeInTheDocument()
  })
})
