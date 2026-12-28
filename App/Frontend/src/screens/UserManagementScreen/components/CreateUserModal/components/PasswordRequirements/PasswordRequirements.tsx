/**
 * Password requirements display component
 */

import { CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import { theme } from '@shared/styles'
import { checkPasswordPolicy } from '@shared/utils'

interface PasswordRequirement {
  key: string
  met: boolean
  text: string
}

/**
 * Display password requirements validation
 * @param param0 - Component props
 * @param param0.value - Password value to validate
 * @param param0.t - Translation function
 * @returns Requirements display component
 */
export function PasswordRequirements({ value, t }: { value: string; t: TFunction }) {
  const checks = checkPasswordPolicy(value)
  const requirements: PasswordRequirement[] = [
    { key: 'min', met: checks.minLength, text: t('auth.register.password_requirements_8_chars', 'Das Passwort muss mindestens 8 Zeichen lang sein.') },
    { key: 'max', met: checks.maxLength, text: t('users.validation.password_too_long', 'Das Passwort darf höchstens 72 Bytes lang sein (Umlaute zählen doppelt, Zeichen wie € dreifach).') },
    { key: 'upper', met: checks.uppercase, text: t('auth.register.password_requirements_uppercase', 'Das Passwort muss mindestens einen Großbuchstaben enthalten.') },
    { key: 'lower', met: checks.lowercase, text: t('auth.register.password_requirements_lowercase', 'Das Passwort muss mindestens einen Kleinbuchstaben enthalten.') },
    { key: 'digit', met: checks.digit, text: t('auth.register.password_requirements_digit', 'Das Passwort muss mindestens eine Ziffer enthalten.') },
    { key: 'special', met: checks.special, text: t('auth.register.password_requirements_special', 'Das Passwort muss mindestens ein Sonderzeichen enthalten.') },
  ]

  return (
    <div style={{ marginTop: '8px', padding: '12px', borderRadius: '6px', backgroundColor: theme.colors.surfaceHint, border: `1px solid ${theme.colors.borderHint}`, marginBottom: '16px' }}>
      <div style={{ fontWeight: 600, fontSize: '12px', marginBottom: '8px', color: theme.colors.textEmphasis }}>
        {t('users.validation.password_requirements_title', 'Passwort-Anforderungen:')}
      </div>
      {requirements.map((req) => (
        <div key={req.key} style={{ display: 'flex', alignItems: 'flex-start', fontSize: '12px', color: req.met ? theme.colors.success : theme.colors.textSubtle, marginBottom: '4px' }}>
          <span style={{ marginRight: '8px', display: 'inline-flex', alignItems: 'center', marginTop: '2px' }}>
            {req.met ? <CheckCircleOutlined /> : <CloseCircleOutlined />}
          </span>
          {req.text}
        </div>
      ))}
    </div>
  )
}
