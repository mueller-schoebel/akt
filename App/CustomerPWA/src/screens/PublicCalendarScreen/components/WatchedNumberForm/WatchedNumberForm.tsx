/**
 * Small form for adding a winning number to the guest-mode watch list.
 * Validates client-side (positive integer) before calling `onAdd` — the
 * consuming hook re-validates independently, since it's also the
 * localStorage-write boundary.
 */

import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { isValidWinningNumber } from '../../../../utils/isValidWinningNumber'
import { Button } from '../../../../components'
import * as styles from './WatchedNumberForm.styles'

/** Props for {@link WatchedNumberForm}. */
export interface WatchedNumberFormProps {
  onAdd: (n: number) => void
}

/**
 * Renders a numeric input + submit button for adding a watched number.
 * @param props - Component props.
 * @param props.onAdd - Called with the parsed number when the input is valid.
 * @returns The form markup.
 */
export function WatchedNumberForm({ onAdd }: WatchedNumberFormProps) {
  const { t } = useTranslation()
  const [value, setValue] = useState('')
  const [error, setError] = useState<string | null>(null)

  /**
   * Validates the entered value and, if valid, calls `onAdd` and clears the input.
   * @param event - The form submit event.
   */
  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    const parsed = Number(value)

    if (!isValidWinningNumber(parsed)) {
      setError(t('watchlist.invalidNumber'))
      return
    }

    setError(null)
    onAdd(parsed)
    setValue('')
  }

  return (
    <form onSubmit={handleSubmit}>
      <div style={styles.form}>
        <label style={styles.label}>
          <span style={styles.labelText}>{t('watchlist.inputLabel')}</span>
          <input
            type="number"
            value={value}
            placeholder={t('watchlist.inputPlaceholder')}
            onChange={(event) => setValue(event.target.value)}
            aria-describedby={error ? 'watched-number-error' : undefined}
            style={styles.input}
          />
        </label>
        <Button type="submit">{t('watchlist.addButton')}</Button>
      </div>
      {error && (
        <p id="watched-number-error" role="alert" style={styles.alert}>
          {error}
        </p>
      )}
    </form>
  )
}

export default WatchedNumberForm
