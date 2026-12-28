import { describe, expect, it } from 'vitest'
import { checkPasswordPolicy, exceedsPasswordByteLimit, meetsPasswordPolicy } from './passwordPolicy'

describe('meetsPasswordPolicy', () => {
  it('accepts a password meeting every backend rule', () => {
    expect(meetsPasswordPolicy('NewPass123!')).toBe(true)
  })

  it.each([
    ['too short', 'Ab1!'],
    ['too long', `Aa1!${'x'.repeat(125)}`],
    ['no uppercase', 'newpass123!'],
    ['no lowercase', 'NEWPASS123!'],
    ['no digit', 'NewPassword!'],
    ['no special character', 'NewPass1234'],
    // The backend's special-character set has neither ` nor ~ (#954).
    ['only a tilde as special character', 'NewPass123~'],
    ['only a backtick as special character', 'NewPass123`'],
  ])('rejects a password with %s', (_label, value) => {
    expect(meetsPasswordPolicy(value)).toBe(false)
  })
})

describe('checkPasswordPolicy', () => {
  it('reports each rule separately', () => {
    expect(checkPasswordPolicy('abc')).toEqual({
      minLength: false,
      maxLength: true,
      uppercase: false,
      lowercase: true,
      digit: false,
      special: false,
    })
  })

  it('does not count an empty password as within the maximum length', () => {
    expect(checkPasswordPolicy('').maxLength).toBe(false)
  })
})

describe('72-byte limit (bcrypt, UTF-8 bytes)', () => {
  it('accepts a password of exactly 72 ASCII bytes', () => {
    expect(meetsPasswordPolicy(`Aa1!${'x'.repeat(68)}`)).toBe(true)
  })

  it('rejects a password of 73 ASCII bytes', () => {
    const value = `Aa1!${'x'.repeat(69)}`
    expect(meetsPasswordPolicy(value)).toBe(false)
    expect(checkPasswordPolicy(value).maxLength).toBe(false)
  })

  it('rejects 25 three-byte characters although the password has fewer than 72 characters', () => {
    // 4 + 25 * 3 = 79 bytes, 29 characters.
    expect(meetsPasswordPolicy(`Aa1!${'€'.repeat(25)}`)).toBe(false)
  })

  it('accepts umlauts up to exactly 72 bytes (two bytes each)', () => {
    expect(meetsPasswordPolicy(`Aa1!${'ä'.repeat(34)}`)).toBe(true)
    expect(meetsPasswordPolicy(`Aa1!${'ä'.repeat(35)}`)).toBe(false)
  })

  it('flags exceedsPasswordByteLimit by bytes, not characters', () => {
    expect(exceedsPasswordByteLimit('x'.repeat(72))).toBe(false)
    expect(exceedsPasswordByteLimit('x'.repeat(73))).toBe(true)
    expect(exceedsPasswordByteLimit('€'.repeat(25))).toBe(true)
  })
})
