/**
 * Password requirement checklist of the reset-password dialog.
 */

import { CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import { theme } from '@shared/styles'
import { checkPasswordPolicy } from '@shared/utils'

/** Props for {@link PasswordRequirements}. */
export interface PasswordRequirementsProps {
  /** The password entered so far. */
  value: string
  /** Translation function. */
  t: TFunction
}

/**
 * Lists each password rule (same rule as the backend) and marks the ones already met.
 * @param props - Component props.
 * @param props.value - The password entered so far.
 * @param props.t - Translation function.
 * @returns The requirement checklist.
 */
export function PasswordRequirements({ value, t }: PasswordRequirementsProps) {
  const checks = checkPasswordPolicy(value)
  const requirements = [
    { key: 'min', met: checks.minLength, text: t('users.validation.password_too_short', 'Das Passwort muss mindestens 8 Zeichen lang sein.') },
    { key: 'max', met: checks.maxLength, text: t('users.validation.password_too_long', 'Das Passwort darf höchstens 72 Bytes lang sein (Umlaute zählen doppelt, Zeichen wie € dreifach).') },
    { key: 'upper', met: checks.uppercase, text: t('users.validation.password_no_uppercase', 'Das Passwort muss mindestens einen Großbuchstaben enthalten.') },
    { key: 'lower', met: checks.lowercase, text: t('users.validation.password_no_lowercase', 'Das Passwort muss mindestens einen Kleinbuchstaben enthalten.') },
    { key: 'digit', met: checks.digit, text: t('users.validation.password_no_digit', 'Das Passwort muss mindestens eine Ziffer enthalten.') },
    { key: 'special', met: checks.special, text: t('users.validation.password_no_special', 'Das Passwort muss mindestens ein Sonderzeichen enthalten.') },
  ]

  return (
    <div
      style={{
        marginTop: '8px',
        padding: '12px',
        borderRadius: '6px',
        backgroundColor: theme.colors.surfaceHint,
        border: `1px solid ${theme.colors.borderHint}`,
        marginBottom: '16px',
      }}
    >
      <div style={{ fontWeight: 600, fontSize: '12px', marginBottom: '8px', color: theme.colors.textEmphasis }}>
        {t('users.validation.password_requirements_title', 'Passwort-Anforderungen:')}
      </div>
      {requirements.map((req) => (
        <div
          key={req.key}
          style={{
            display: 'flex',
            alignItems: 'flex-start',
            fontSize: '12px',
            color: req.met ? theme.colors.success : theme.colors.textSubtle,
            marginBottom: '4px',
            lineHeight: '1.4',
          }}
        >
          <span style={{ marginRight: '8px', display: 'inline-flex', alignItems: 'center', marginTop: '2px' }}>
            {req.met ? (
              <CheckCircleOutlined style={{ color: theme.colors.success }} />
            ) : (
              <CloseCircleOutlined style={{ color: theme.colors.iconInactive }} />
            )}
          </span>
          <span>{req.text}</span>
        </div>
      ))}
    </div>
  )
}
