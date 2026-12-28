/**
 * Re-authentication field: admin-privilege actions on other accounts (#868) and
 * changes to the signed-in user's own credentials in the profile dialog (#954).
 */

import { Form, Input } from 'antd'
import type { TFunction } from 'i18next'

/** Props for {@link CurrentPasswordField}. */
export interface CurrentPasswordFieldProps {
  t: TFunction
  /** Already-translated help text below the field; defaults to the admin re-auth hint. */
  hint?: string
}

/**
 * Required password field asking the signed-in admin for their own current password.
 *
 * Rendered only when the backend requires re-authentication (creating an admin,
 * promoting a user to admin, resetting any user's password, changing the email of
 * another admin; demoting, deactivating or deleting an admin, or granting a new
 * permission, #991); an unmounted field is left out of the submitted form values.
 * @param props - Component props
 * @param props.t - Translation function
 * @param props.hint - Optional help text replacing the default admin re-auth hint
 * @returns The form item bound to `current_password`
 */
export function CurrentPasswordField({ t, hint }: CurrentPasswordFieldProps) {
  return (
    <Form.Item
      name="current_password"
      label={t('users.reauth.current_password', 'Ihr aktuelles Passwort')}
      extra={
        hint ??
        t(
          'users.reauth.hint',
          'Diese Änderung vergibt oder betrifft Administratorrechte. Bestätigen Sie sie mit Ihrem eigenen Passwort.'
        )
      }
      rules={[
        {
          required: true,
          message: t(
            'users.validation.current_password_required',
            'Bitte geben Sie Ihr aktuelles Passwort ein.'
          ),
        },
      ]}
    >
      <Input.Password autoComplete="current-password" />
    </Form.Item>
  )
}
