/**
 * Button Component
 *
 * A styled `<button>` with primary/secondary variants, using the same
 * token colors everywhere so every screen's actions look consistent.
 */

import type { ButtonHTMLAttributes } from 'react'
import * as styles from './Button.styles'

/** Props for {@link Button}. */
export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary'
}

/**
 * Renders a styled button in the primary or secondary variant.
 * @param props - Component props.
 * @param props.variant - Visual variant; defaults to `'primary'`.
 * @param props.style - Optional style overrides merged onto the variant's base style.
 * @param props.disabled - Standard HTML disabled attribute; also dims the button.
 * @param props.className - Optional extra class name(s), merged with the press-feedback class.
 * @returns The button markup.
 */
export function Button({ variant = 'primary', style, disabled, className, ...rest }: ButtonProps) {
  const base = variant === 'primary' ? styles.primary : styles.secondary
  return (
    <button
      {...rest}
      disabled={disabled}
      className={['pwa-pressable', className].filter(Boolean).join(' ')}
      style={{ ...base, ...(disabled ? styles.disabled : {}), ...style }}
    />
  )
}

export default Button
