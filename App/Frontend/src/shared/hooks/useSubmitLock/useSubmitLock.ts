import { useRef, useState } from 'react'

/**
 * Runs a submit handler only once at a time (#265): a second click while the request is
 * still open is dropped. The lock is a ref, so it holds before the button has re-rendered.
 * @param submit - Handler that saves the data.
 * @returns The locked handler and whether it is running (for the button's loading state).
 */
export function useSubmitLock<A extends unknown[]>(
  submit: (...args: A) => Promise<void>
): [(...args: A) => Promise<void>, boolean] {
  const running = useRef(false)
  const [submitting, setSubmitting] = useState(false)

  /**
   * Calls the handler unless it is already running.
   * @param args - Arguments for the handler.
   */
  const lockedSubmit = async (...args: A) => {
    if (running.current) return
    running.current = true
    setSubmitting(true)
    try {
      await submit(...args)
    } finally {
      running.current = false
      setSubmitting(false)
    }
  }

  return [lockedSubmit, submitting]
}
