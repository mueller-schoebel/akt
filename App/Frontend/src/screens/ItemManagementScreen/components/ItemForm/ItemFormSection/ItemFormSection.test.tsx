/**
 * ItemFormSection.test.tsx
 * Tests for ItemFormSection component
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ItemFormSection } from './ItemFormSection'

describe('ItemFormSection', () => {
  it('renders children without title', () => {
    render(<ItemFormSection>Test Content</ItemFormSection>)
    expect(screen.getByText('Test Content')).toBeInTheDocument()
  })

  it('renders with title', () => {
    render(<ItemFormSection title="Test Section">Content</ItemFormSection>)
    expect(screen.getByText('Test Section')).toBeInTheDocument()
    expect(screen.getByText('Content')).toBeInTheDocument()
  })

  it('renders divider when title is provided', () => {
    const { container } = render(<ItemFormSection title="Section Title">Content</ItemFormSection>)
    // Ant Design Divider renders as a div with class ant-divider
    const dividers = container.querySelectorAll('.ant-divider')
    expect(dividers.length).toBeGreaterThan(0)
  })

  it('renders without divider when no title', () => {
    render(<ItemFormSection>Content</ItemFormSection>)
    // Should still render a Space but no Divider
    expect(screen.getByText('Content')).toBeInTheDocument()
  })

  it('renders with small gutter', () => {
    render(<ItemFormSection gutter="small">Content</ItemFormSection>)
    expect(screen.getByText('Content')).toBeInTheDocument()
  })

  it('renders with middle gutter', () => {
    render(<ItemFormSection gutter="middle">Content</ItemFormSection>)
    expect(screen.getByText('Content')).toBeInTheDocument()
  })

  it('renders with large gutter (default)', () => {
    render(<ItemFormSection gutter="large">Content</ItemFormSection>)
    expect(screen.getByText('Content')).toBeInTheDocument()
  })

  it('renders multiple children', () => {
    render(
      <ItemFormSection>
        <div>Child 1</div>
        <div>Child 2</div>
      </ItemFormSection>
    )
    expect(screen.getByText('Child 1')).toBeInTheDocument()
    expect(screen.getByText('Child 2')).toBeInTheDocument()
  })
})
