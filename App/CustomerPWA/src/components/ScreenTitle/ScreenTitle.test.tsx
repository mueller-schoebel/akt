/**
 * ScreenTitle tests.
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ScreenTitle } from './ScreenTitle'

describe('ScreenTitle', () => {
  it('renders the title as the screen heading', () => {
    render(<ScreenTitle title="Meine Preise" />)

    expect(screen.getByRole('heading', { level: 1, name: 'Meine Preise' })).toBeInTheDocument()
  })

  it('renders a subtitle only when one is given', () => {
    const { rerender } = render(<ScreenTitle title="Konto" />)
    expect(screen.queryByText('Deine Daten')).not.toBeInTheDocument()

    rerender(<ScreenTitle title="Konto" subtitle="Deine Daten" />)
    expect(screen.getByText('Deine Daten')).toBeInTheDocument()
  })
})
