/**
 * CustomerOriginTag Component Tests
 */

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { CustomerOriginTag } from './CustomerOriginTag'

describe('CustomerOriginTag', () => {
  it.each([
    ['organizer', 'Daten vom Veranstalter'],
    ['customer', 'Daten vom Kunden (App)'],
    [null, 'Herkunft der Daten unbekannt'],
    [undefined, 'Herkunft der Daten unbekannt'],
  ] as const)('shows the origin %s', (origin, label) => {
    render(<CustomerOriginTag origin={origin} />)

    expect(screen.getByText(label)).toBeInTheDocument()
  })
})
