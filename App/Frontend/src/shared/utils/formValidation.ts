import type { FormInstance } from 'antd'

interface FormValidationErrorLike {
  errorFields: { name: (string | number)[] }[]
}

/**
 * Checks if an error is an Ant Design `Form.validateFields()` rejection
 * (has an `errorFields` array) rather than e.g. an API error thrown from
 * the same try block.
 * @param err - The caught error.
 * @returns `true` if `err` looks like a form validation rejection.
 */
export function isFormValidationError(err: unknown): err is FormValidationErrorLike {
  return (
    typeof err === 'object' &&
    err !== null &&
    'errorFields' in err &&
    Array.isArray((err as FormValidationErrorLike).errorFields)
  )
}

/**
 * Scrolls to and focuses the first invalid field after a manual
 * `form.validateFields()` rejection, for forms submitted via a Modal's
 * `onOk` rather than the Form's own `onFinish` (where antd's
 * `scrollToFirstError` prop already handles this).
 * @param form - The Ant Design form instance the fields belong to.
 * @param err - The error caught from `form.validateFields()`.
 * @returns `true` if `err` was a validation error and the scroll was triggered.
 */
export function scrollToFirstFormError(form: FormInstance, err: unknown): boolean {
  if (!isFormValidationError(err) || err.errorFields.length === 0) return false
  form.scrollToField(err.errorFields[0].name, { behavior: 'smooth', block: 'center' })
  return true
}
