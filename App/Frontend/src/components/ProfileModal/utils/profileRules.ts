import type { FormRule } from 'antd'
import type { TFunction } from 'i18next'
import { exceedsPasswordByteLimit, meetsPasswordPolicy } from '@shared/utils'

/** Validation rules of the profile dialog's fields. */
export interface ProfileFormRules {
  email: FormRule[]
  password: FormRule[]
  confirmPassword: FormRule[]
}

/**
 * Trims an email before the format check, matching what the backend stores.
 * @param value - The entered email.
 * @returns The trimmed email.
 */
const trimEmail = (value?: string) => value?.trim()

/**
 * Builds the profile dialog's field rules: a required, valid email; an optional new password
 * that must meet the backend's rules; and a confirmation that must match when a new
 * password was entered.
 * @param t - Translation function.
 * @returns The rules per field.
 */
export function getProfileFormRules(t: TFunction): ProfileFormRules {
  /**
   * Accepts an empty new password (unchanged) or one meeting the backend's rules.
   * @param _rule - Unused rule object.
   * @param value - The entered password.
   * @returns A promise rejecting with the translated rule message on a weak or over-long password.
   */
  const validatePassword = (_rule: unknown, value?: string) => {
    if (!value || meetsPasswordPolicy(value)) return Promise.resolve()
    return Promise.reject(
      new Error(
        exceedsPasswordByteLimit(value)
          ? t('errors.user.password_too_long')
          : t('profile.validation.password_too_weak')
      )
    )
  }

  /**
   * Requires the confirmation to match once a new password was entered.
   * @param form - The form's value getter.
   * @param form.getFieldValue - Reads another field's current value.
   * @returns The confirmation rule.
   */
  const confirmRule: FormRule = ({ getFieldValue }) => ({
    /**
     * Checks the confirmation against the entered new password.
     * @param _rule - Unused rule object.
     * @param value - The entered confirmation.
     * @returns A promise rejecting with the translated message when missing or different.
     */
    validator: (_rule: unknown, value?: string) => {
      const password = getFieldValue('password') as string | undefined
      if (!password) return Promise.resolve()
      if (!value) return Promise.reject(new Error(t('profile.validation.confirm_password_required')))
      return value === password
        ? Promise.resolve()
        : Promise.reject(new Error(t('profile.validation.confirm_password_mismatch')))
    },
  })

  return {
    email: [
      { required: true, whitespace: true, message: t('profile.validation.email_required') },
      { type: 'email', transform: trimEmail, message: t('profile.validation.email_invalid') },
    ],
    password: [{ validator: validatePassword }],
    confirmPassword: [confirmRule],
  }
}
