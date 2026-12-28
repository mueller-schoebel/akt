import { useCallback, useEffect, useRef } from 'react'
import { analyticsService, toCountBucket } from '@shared/services/analytics'
import type { EventProps } from '@shared/services/analytics'

type FormName = EventProps<'form_opened'>['form']
type FormMode = EventProps<'form_opened'>['mode']

/**
 * Usability tracking for a form that is not rendered by `EntityList` (AT-268).
 *
 * Provides the validation-failure handler for any antd `<Form onFinishFailed>` and, for
 * modal forms, the opened / submitted / abandoned events. Only the form name, the mode and
 * the NUMBER of invalid fields (bucketed) are reported, never field names or values.
 * `EntityList` reports opened/submitted/abandoned for its own modal forms centrally.
 * @param form - Allowlisted form name.
 * @param mode - Whether a new entity is created or an existing one edited.
 * @param open - For modals: current open state; a closed to open transition reports `form_opened`.
 * @returns `onFinishFailed` for the form plus `trackSubmitted` / `trackAbandoned` callbacks.
 */
export function useFormTracking(form: FormName, mode: FormMode, open?: boolean) {
  const modeRef = useRef(mode)
  modeRef.current = mode

  useEffect(() => {
    if (open) analyticsService.trackEvent('form_opened', { form, mode: modeRef.current })
  }, [open, form])

  const onFinishFailed = useCallback(
    (info: { errorFields: readonly unknown[] }) =>
      analyticsService.trackEvent('form_validation_failed', {
        form,
        fields_invalid_bucket: toCountBucket(info.errorFields.length),
      }),
    [form]
  )
  const trackSubmitted = useCallback(
    () => analyticsService.trackEvent('form_submitted', { form, mode: modeRef.current }),
    [form]
  )
  const trackAbandoned = useCallback(
    () => analyticsService.trackEvent('form_abandoned', { form, mode: modeRef.current }),
    [form]
  )
  return { onFinishFailed, trackSubmitted, trackAbandoned }
}
