/**
 * ContactForm Component
 *
 * The Konto screen's name+address self-service form. Submitting it is a
 * proposal awaiting organizer review, never a direct write — which is why
 * the values it edits are kept apart from the confirmed identity the
 * ProfileCard header shows.
 */

import { useTranslation } from 'react-i18next'
import { Button, FormField } from '../../../../components'
import type { ContactFormValues } from './contactFormValues'
import * as styles from './ContactForm.styles'

/** Props for {@link ContactForm}. */
export interface ContactFormProps {
  /** Current field values. */
  values: ContactFormValues
  /** Called with the changed field and its new value. */
  onChange: (field: keyof ContactFormValues, value: string) => void
  /** Called on form submit. */
  onSubmit: (event: React.FormEvent) => void
  /** Whether a submission is in flight; disables the submit button. */
  saving: boolean
  /** Translated submit failure, or null. */
  error: string | null
  /** Whether the last submission succeeded. */
  saved: boolean
}

/**
 * Renders the contact-details form with its submit state and notices.
 * @param props - Component props.
 * @param props.values - Current field values.
 * @param props.onChange - Called with the changed field and its new value.
 * @param props.onSubmit - Called on form submit.
 * @param props.saving - Whether a submission is in flight.
 * @param props.error - Translated submit failure, or null.
 * @param props.saved - Whether the last submission succeeded.
 * @returns The contact form markup.
 */
export function ContactForm({
  values,
  onChange,
  onSubmit,
  saving,
  error,
  saved,
}: ContactFormProps) {
  const { t } = useTranslation()

  const fields: { name: keyof ContactFormValues; label: string }[] = [
    { name: 'firstName', label: t('konto.firstNameLabel') },
    { name: 'lastName', label: t('konto.lastNameLabel') },
    { name: 'street', label: t('konto.streetLabel') },
    { name: 'city', label: t('konto.cityLabel') },
    { name: 'postalCode', label: t('konto.postalCodeLabel') },
  ]

  return (
    <form onSubmit={onSubmit}>
      {fields.map((field) => (
        <FormField
          key={field.name}
          label={field.label}
          value={values[field.name]}
          onChange={(event) => onChange(field.name, event.target.value)}
        />
      ))}
      {error && (
        <p role="alert" style={styles.alert}>
          {error}
        </p>
      )}
      <Button type="submit" disabled={saving}>
        {saving ? t('common.loading') : t('konto.contactSaveButton')}
      </Button>
      {saved && (
        <p role="status" style={styles.savedNotice}>
          {t('konto.contactSaved')}
        </p>
      )}
    </form>
  )
}

export default ContactForm
