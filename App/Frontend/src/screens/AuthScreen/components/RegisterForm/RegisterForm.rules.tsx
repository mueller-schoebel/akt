/* eslint-disable jsdoc/require-jsdoc */
import type { FormInstance } from 'antd'
import type { Rule } from 'antd/es/form'
import type { TFunction } from 'i18next'
import { exceedsPasswordByteLimit } from '@shared/utils'
import { styles } from './RegisterForm.styles'

export const getRegisterRules = (t: TFunction) => ({
  username: [
    { required: true, message: t('auth.register.username_required') },
    { min: 3, message: t('auth.register.username_min_length') },
    { max: 50, message: t('auth.register.username_max_length') },
    {
      pattern: /^[a-zA-Z0-9][a-zA-Z0-9._-]*$/,
      message: t('auth.register.username_pattern'),
    },
    {
      validator: (_: unknown, value: string) => {
        if (value && (/\.\./.test(value) || /__/.test(value) || /--/.test(value))) {
          return Promise.reject(new Error(t('auth.register.username_consecutive_special_chars')))
        }
        return Promise.resolve()
      },
    },
  ] as Rule[],

  email: [
    { required: true, message: t('auth.register.email_required') },
    { type: 'email', message: t('auth.register.email_invalid') },
  ] as Rule[],

  password: [
    { required: true, message: t('auth.register.password_required') },
    { min: 8, message: t('auth.register.password_min_length') },
    {
      validator: (_: unknown, value: string) =>
        !value || !exceedsPasswordByteLimit(value)
          ? Promise.resolve()
          : Promise.reject(new Error(t('errors.user.password_too_long'))),
    },
    {
      pattern: /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()_\-+=[\]{};':"\\|,.<>/?]).{8,}$/,
      message: t('auth.register.password_pattern'),
    },
  ] as Rule[],

  confirmPassword: (form: FormInstance): Rule[] => [
    { required: true, message: t('auth.register.confirm_password_required') },
    () => ({
      validator(_: unknown, value: string) {
        if (!value || form.getFieldValue('password') === value) {
          return Promise.resolve()
        }
        return Promise.reject(new Error(t('auth.register.confirm_password_mismatch')))
      },
    }),
  ],
})

export const getPasswordTooltipTitle = (t: TFunction) => (
  <div>
    <strong>{t('auth.register.password_requirements')}:</strong>
    <ul style={styles.passwordRequirementsList}>
      <li>{t('auth.register.password_requirements_8_chars')}</li>
      <li>{t('auth.register.password_requirements_uppercase')}</li>
      <li>{t('auth.register.password_requirements_lowercase')}</li>
      <li>{t('auth.register.password_requirements_digit')}</li>
      <li>{t('auth.register.password_requirements_special')}</li>
    </ul>
  </div>
)
