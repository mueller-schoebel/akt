/**
 * The Konto contact form's value shape and its blank starting state.
 *
 * Kept out of ContactForm.tsx so that file only exports a component
 * (react-refresh/only-export-components).
 */

/** The editable contact fields, all required on submit. */
export interface ContactFormValues {
  firstName: string
  lastName: string
  street: string
  city: string
  postalCode: string
}

/** A blank set of field values — the form's state before a contact loads. */
export const EMPTY_CONTACT_FORM_VALUES: ContactFormValues = {
  firstName: '',
  lastName: '',
  street: '',
  city: '',
  postalCode: '',
}
