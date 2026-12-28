export const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
export const PASSWORD_MIN_LENGTH = 8 as const
export const USERNAME_MIN_LENGTH = 3 as const
export const USERNAME_MAX_LENGTH = 50 as const
export const PHONE_REGEX = /^(\+49|0)[0-9]{8,}$/
export const PASSWORD_REQUIREMENTS =
  'Password must be 8 characters or more and at most 72 bytes, contain uppercase, lowercase, digit, and special character' as const
export const PASSWORD_SPECIAL_CHARS = '!@#$%^&*()-_+=[]{}|;:,.<>?' as const
