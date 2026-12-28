import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import i18n from '@shared/i18n/i18n'
import { PasswordRequirements } from './PasswordRequirements'

const t = i18n.t.bind(i18n)
const MAX_ROW_TEXT =
  'Das Passwort darf höchstens 72 Bytes lang sein (Umlaute zählen doppelt, Zeichen wie € dreifach).'

/**
 * Returns the checklist row that states the 72-byte limit.
 * @returns The row element.
 */
function maxRow(): HTMLElement {
  const row = screen.getByText(MAX_ROW_TEXT).closest('div')
  if (!row) throw new Error('72-byte row not rendered')
  return row
}

describe('PasswordRequirements (create dialog)', () => {
  it('marks a password of exactly 72 bytes as within the limit', () => {
    render(<PasswordRequirements value={`Aa1!${'x'.repeat(68)}`} t={t} />)
    expect(maxRow().querySelector('[aria-label="check-circle"]')).not.toBeNull()
  })

  it('marks a password of 73 bytes as over the limit', () => {
    render(<PasswordRequirements value={`Aa1!${'x'.repeat(69)}`} t={t} />)
    expect(maxRow().querySelector('[aria-label="close-circle"]')).not.toBeNull()
  })

  it('counts 25 three-byte characters (75 bytes) as over the limit', () => {
    render(<PasswordRequirements value={'€'.repeat(25)} t={t} />)
    expect(maxRow().querySelector('[aria-label="close-circle"]')).not.toBeNull()
  })
})
