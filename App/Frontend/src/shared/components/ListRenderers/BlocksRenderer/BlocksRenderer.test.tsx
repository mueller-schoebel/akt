/**
 * BlocksRenderer Component Tests
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { BlocksRenderer } from './BlocksRenderer'

describe('BlocksRenderer', () => {
  it('renders no blocks message when empty', () => {
    render(<BlocksRenderer blocks={[]} />)
    expect(screen.getByText('Keine Blöcke')).toBeInTheDocument()
  })

  it('renders no blocks message when undefined', () => {
    render(<BlocksRenderer blocks={undefined} />)
    expect(screen.getByText('Keine Blöcke')).toBeInTheDocument()
  })

  it('says that all units are drawn on one day instead of "no blocks"', () => {
    render(<BlocksRenderer blocks={[]} allOnOneDay />)
    expect(screen.getByText('Alle an einem Tag')).toBeInTheDocument()
    expect(screen.queryByText('Keine Blöcke')).not.toBeInTheDocument()
  })

  it('displays block assignments', () => {
    const blocks = [
      { id: 1, block_name: 'Block A', quantity: 5 },
      { id: 2, block_name: 'Block B', quantity: 3 },
    ]
    render(<BlocksRenderer blocks={blocks} />)

    expect(screen.getByText(/Block A/)).toBeInTheDocument()
    expect(screen.getByText(/\(5\)/)).toBeInTheDocument()
    expect(screen.getByText(/Block B/)).toBeInTheDocument()
    expect(screen.getByText(/\(3\)/)).toBeInTheDocument()
  })

  it('respects maxItemsDisplay limit', () => {
    const blocks = [
      { id: 1, block_name: 'Block A', quantity: 5 },
      { id: 2, block_name: 'Block B', quantity: 3 },
      { id: 3, block_name: 'Block C', quantity: 2 },
      { id: 4, block_name: 'Block D', quantity: 1 },
    ]
    render(<BlocksRenderer blocks={blocks} maxItemsDisplay={3} />)

    expect(screen.getByText(/Block A/)).toBeInTheDocument()
    expect(screen.getByText(/Block B/)).toBeInTheDocument()
    expect(screen.getByText(/Block C/)).toBeInTheDocument()
    expect(screen.queryByText(/Block D/)).not.toBeInTheDocument()
    expect(screen.getByText(/\+1 mehr/)).toBeInTheDocument()
  })

  it('does not show more count when all items displayed', () => {
    const blocks = [
      { id: 1, block_name: 'Block A', quantity: 5 },
      { id: 2, block_name: 'Block B', quantity: 3 },
    ]
    render(<BlocksRenderer blocks={blocks} maxItemsDisplay={3} />)

    expect(screen.queryByText(/\+ mehr/)).not.toBeInTheDocument()
  })
})
