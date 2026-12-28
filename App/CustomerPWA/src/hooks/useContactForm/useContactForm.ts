/**
 * Loads and submits the Konto screen's contact-details self-service form.
 *
 * Extracted from KontoScreen to keep it under this repo's 200-line
 * convention. Load and submit failures are kept separate: only a failed
 * load offers a retry, and a failed submit must not replace the form
 * with an error page.
 */

import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { contactService, ContactApiError, type Contact } from '../../services/contactService'
import {
  EMPTY_CONTACT_FORM_VALUES,
  type ContactFormValues,
} from '../../screens/KontoScreen/components/ContactForm'

/** Return shape of {@link useContactForm}. */
export interface UseContactFormResult {
  contact: Contact | null
  values: ContactFormValues
  loadError: string | null
  submitError: string | null
  saved: boolean
  saving: boolean
  /** Whether the initial GET has resolved (success or failure) — gates the loading placeholder. */
  initialLoadDone: boolean
  handleFieldChange: (field: keyof ContactFormValues, value: string) => void
  handleSubmit: (event: React.FormEvent) => Promise<void>
  handleRetry: () => void
}

/**
 * Manages the Konto contact form's load/edit/submit lifecycle for one org.
 * @param orgSlug - The current organization's public slug, if known.
 * @param accessToken - The authenticated account's JWT access token, if logged in.
 * @param rememberEmail - Backfills the account's email once the contact GET reveals it.
 * @returns The form's current state and handlers.
 */
export function useContactForm(
  orgSlug: string | undefined,
  accessToken: string | null,
  rememberEmail: (email: string) => void
): UseContactFormResult {
  const { t } = useTranslation()

  const [contact, setContact] = useState<Contact | null>(null)
  const [values, setValues] = useState<ContactFormValues>(EMPTY_CONTACT_FORM_VALUES)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [loadAttempt, setLoadAttempt] = useState(0)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const [saving, setSaving] = useState(false)

  const resolveError = useCallback(
    (err: unknown) =>
      err instanceof ContactApiError
        ? t(`errors.${err.errorCode}`, t('errors.generic'))
        : t('errors.generic'),
    [t]
  )

  /**
   * Adopts a contact response as the single source of truth for the form
   * fields, so a server-side normalization (trimmed/truncated values) is
   * reflected immediately rather than at next load.
   * @param result - The contact as the server just returned it.
   */
  const applyContact = useCallback(
    (result: Contact) => {
      setContact(result)
      // The pending change is what this account last proposed, so that —
      // not the still-live confirmed row — is what the form should edit.
      const source = result.pendingContactChange ?? result
      setValues({
        firstName: source.firstName ?? '',
        lastName: source.lastName ?? '',
        street: source.street ?? '',
        city: source.city ?? '',
        postalCode: source.postalCode ?? '',
      })
      if (result.email) rememberEmail(result.email)
    },
    [rememberEmail]
  )

  useEffect(() => {
    if (!accessToken || !orgSlug) return
    let cancelled = false
    setLoadError(null)
    contactService
      .getContact(orgSlug, accessToken)
      .then((result) => {
        if (!cancelled) applyContact(result)
      })
      .catch((err: unknown) => {
        if (!cancelled) setLoadError(resolveError(err))
      })
    return () => {
      cancelled = true
    }
  }, [accessToken, orgSlug, resolveError, applyContact, loadAttempt])

  /**
   * Updates one contact field and resets the saved status notice.
   * @param field - The field that changed.
   * @param value - Its new value.
   */
  const handleFieldChange = (field: keyof ContactFormValues, value: string) => {
    setValues((current) => ({ ...current, [field]: value }))
    setSaved(false)
  }

  /**
   * Submits the contact-details form for organizer review.
   * @param event - The form submit event.
   */
  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!orgSlug || !accessToken) return
    setSubmitError(null)
    setSaved(false)
    setSaving(true)
    try {
      const updated = await contactService.proposeContact(orgSlug, values, accessToken)
      applyContact(updated)
      setSaved(true)
    } catch (err) {
      setSubmitError(resolveError(err))
    } finally {
      setSaving(false)
    }
  }

  /** Re-runs the initial contact GET after a failed load. */
  const handleRetry = () => {
    setLoadAttempt((attempt) => attempt + 1)
  }

  return {
    contact,
    values,
    loadError,
    submitError,
    saved,
    saving,
    // The initial GET either resolves with the contact (possibly all-null
    // fields) or fails into `loadError` — either way that's "loaded"; only
    // the in-flight state in between shows the loading placeholder instead
    // of the form, mirroring MyPrizesScreen's `assignments === null` gating.
    initialLoadDone: contact !== null || loadError !== null,
    handleFieldChange,
    handleSubmit,
    handleRetry,
  }
}
