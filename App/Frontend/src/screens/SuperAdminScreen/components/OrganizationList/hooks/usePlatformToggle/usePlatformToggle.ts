import { useEffect, useState } from 'react'
import type { MessageInstance } from 'antd/es/message/interface'
import { translateApiError } from '@shared/utils'

interface UsePlatformToggleProps {
  message: MessageInstance
  initial: boolean
  /** Reads the stored value. */
  load: () => Promise<boolean>
  /** Persists a value and resolves with the stored one. */
  save: (checked: boolean) => Promise<boolean>
  /** Already translated, so the i18n key check sees each key at its `t()` call. */
  messages: {
    loadError: string
    toggleError: string
    enabledSuccess: string
    disabledSuccess: string
  }
}

/** What a platform `Switch` needs. */
export interface UsePlatformToggleResult {
  enabled: boolean
  loading: boolean
  toggle: (checked: boolean) => Promise<void>
}

/**
 * Loads and updates a Super-Admin-only on/off platform setting.
 *
 * Loads the current value on mount via `load`, and on toggle calls `save`,
 * optimistically flipping the UI and reverting it if the request fails.
 * @param props - Hook props.
 * @param props.message - Ant Design `message` instance (from `App.useApp()`) for success/error toasts.
 * @param props.initial - Value shown until `load` resolves.
 * @param props.load - Reads the stored value.
 * @param props.save - Persists a new value and resolves with the stored one.
 * @param props.messages - Translated toast texts.
 * @returns The current enabled state, loading flag, and a `toggle` handler for a `Switch`'s `onChange`.
 */
export function usePlatformToggle({
  message,
  initial,
  load,
  save,
  messages,
}: UsePlatformToggleProps): UsePlatformToggleResult {
  const [enabled, setEnabled] = useState(initial)
  const [loading, setLoading] = useState(false)

  // Captured once: later identities of these props must not re-trigger the load.
  const [onMount] = useState({ load, message, loadError: messages.loadError })

  useEffect(() => {
    let cancelled = false
    onMount
      .load()
      .then((value) => {
        if (!cancelled) setEnabled(value)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          onMount.message.error(translateApiError(err, onMount.loadError))
        }
      })
    return () => {
      cancelled = true
    }
  }, [onMount])

  /**
   * Persist a new state, optimistically updating the UI and reverting it if
   * the request fails.
   * @param checked - The new `Switch` value.
   * @returns A promise that resolves once the update (or its rollback) completes.
   */
  const toggle = async (checked: boolean) => {
    const previous = enabled
    setEnabled(checked)
    setLoading(true)
    try {
      const updated = await save(checked)
      setEnabled(updated)
      message.success(updated ? messages.enabledSuccess : messages.disabledSuccess)
    } catch (err: unknown) {
      setEnabled(previous)
      message.error(translateApiError(err, messages.toggleError))
    } finally {
      setLoading(false)
    }
  }

  return { enabled, loading, toggle }
}
