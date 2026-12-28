/**
 * Modal Component
 *
 * A centered dialog over a dismissable backdrop — used for content
 * triggered by tapping something (e.g. a calendar door tile) so the
 * result appears right where attention already is, instead of in a
 * panel elsewhere on the page.
 */

import { useEffect, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { X } from 'lucide-react'
import * as styles from './Modal.styles'

/** Props for {@link Modal}. */
export interface ModalProps {
  title: string
  onClose: () => void
  children: ReactNode
}

/**
 * Renders a centered modal dialog, closable via backdrop click, the
 * close button, or the Escape key.
 * @param props - Component props.
 * @param props.title - The dialog's heading.
 * @param props.onClose - Called when the dialog should close.
 * @param props.children - The dialog's content.
 * @returns The modal markup.
 */
export function Modal({ title, onClose, children }: ModalProps) {
  const { t } = useTranslation()

  useEffect(() => {
    /**
     * Closes the modal when Escape is pressed.
     * @param event - The keydown event.
     */
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  return (
    <div style={styles.backdrop} onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="pwa-door-reveal"
        style={styles.dialog}
        onClick={(event) => event.stopPropagation()}
      >
        <div style={styles.header}>
          <h2 style={styles.title}>{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('modal.close')}
            style={styles.closeButton}
          >
            <X size={18} strokeWidth={2} aria-hidden="true" />
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}

export default Modal
