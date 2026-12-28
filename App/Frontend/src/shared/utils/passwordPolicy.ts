/**
 * The password rule of the backend (`validate_password_strength` in
 * `App/Backend/app/core/shared/utils/user_validation.py`), mirrored exactly so a
 * password the UI accepts is never rejected by the server. Single source for every
 * password form in the frontend.
 */

/** Minimum password length, in characters. */
const PASSWORD_MIN_LENGTH = 8
/** Maximum password length, in UTF-8 bytes (bcrypt's limit; the backend rejects more). */
const PASSWORD_MAX_BYTES = 72
/** Special characters the backend accepts (no backtick, no tilde). */
const PASSWORD_SPECIAL_CHARS = '!@#$%^&*()_-+=[]{};\':"\\|,.<>/?'

/** Result of checking a password against each rule. */
export interface PasswordPolicyChecks {
  minLength: boolean
  /** At most 72 UTF-8 bytes, and not empty. */
  maxLength: boolean
  uppercase: boolean
  lowercase: boolean
  digit: boolean
  special: boolean
}

/**
 * Returns true if the password is longer than bcrypt can hash: more than 72 UTF-8
 * bytes (umlauts count two, e.g. '€' three). Same check as `exceeds_bcrypt_limit`
 * in the backend.
 * @param value - The password.
 * @returns True if the password exceeds the byte limit.
 */
export function exceedsPasswordByteLimit(value: string): boolean {
  return new TextEncoder().encode(value).length > PASSWORD_MAX_BYTES
}

/**
 * Checks a password against each rule separately (for requirement checklists).
 * @param value - The password.
 * @returns One flag per rule.
 */
export function checkPasswordPolicy(value: string): PasswordPolicyChecks {
  return {
    minLength: value.length >= PASSWORD_MIN_LENGTH,
    maxLength: value.length > 0 && !exceedsPasswordByteLimit(value),
    uppercase: /[A-Z]/.test(value),
    lowercase: /[a-z]/.test(value),
    digit: /\d/.test(value),
    special: [...value].some((char) => PASSWORD_SPECIAL_CHARS.includes(char)),
  }
}

/**
 * Checks a password against the complete backend rule.
 * @param value - The password.
 * @returns True if the server will accept the password's strength.
 */
export function meetsPasswordPolicy(value: string): boolean {
  return Object.values(checkPasswordPolicy(value)).every(Boolean)
}
