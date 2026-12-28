/**
 * DrawLockedAlert Component
 * Warning banner shown on prize/block management screens once the current
 * year's draw has been run (AT-146) — dumb component, accepts the
 * translated message as a prop.
 */

import { Alert } from 'antd'
import { styles } from './DrawLockedAlert.styles'

/**
 * DrawLockedAlertProps - Props for DrawLockedAlert component
 */
export interface DrawLockedAlertProps {
  message: string
}

/**
 * DrawLockedAlert - Warning banner for a draw-locked management screen.
 * @param root0 - Component props.
 * @param root0.message - Translated warning text to display.
 * @returns Alert banner element.
 */
export function DrawLockedAlert({ message }: DrawLockedAlertProps) {
  return <Alert type="warning" showIcon title={message} style={styles.alert} />
}
