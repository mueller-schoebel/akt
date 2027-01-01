/**
 * LateClaimTag Component Tests
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { LateClaimTag } from './LateClaimTag'

const CLAIMED_AT = '2025-12-20T12:00:00+00:00'

describe('LateClaimTag', () => {
  it('shows that and when the number was claimed after the draw', () => {
    render(<LateClaimTag claimedAt={CLAIMED_AT} />)

    expect(screen.getByText(/Nach der Ziehung eingelöst: .*20.*2025/)).toBeInTheDocument()
  })

  it.each([null, undefined])('renders nothing for %s', (claimedAt) => {
    const { container } = render(<LateClaimTag claimedAt={claimedAt} />)

    expect(container).toBeEmptyDOMElement()
  })
})
