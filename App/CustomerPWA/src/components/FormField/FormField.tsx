/**
 * FormField Component
 *
 * A styled `<label>` + `<input>` pair, sharing one consistent look across
 * every form in the app (login, register, watch-number, delivery method).
 */

import type { InputHTMLAttributes } from 'react'
import * as styles from './FormField.styles'

/** Props for {@link FormField}. */
export interface FormFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
}

/**
 * Renders a styled label + input pair.
 * @param props - Component props.
 * @param props.label - The field's label text.
 * @returns The form field markup.
 */
export function FormField({ label, ...inputProps }: FormFieldProps) {
  return (
    <label style={styles.field}>
      <span style={styles.label}>{label}</span>
      <input {...inputProps} style={styles.input} />
    </label>
  )
}

export default FormField
