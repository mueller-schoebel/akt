import { useCallback, useState } from 'react'
import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { Modal, Drawer, Button } from 'antd'
import { ArrowLeftOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { useIsMobile } from '@shared/hooks'
import * as styles from './ResponsiveModal.styles'

/**
 * Props for the ResponsiveModal component.
 */
export interface ResponsiveModalProps {
  /** Title displayed in the modal header (desktop) or drawer header with back arrow (mobile) */
  title: ReactNode
  /** Whether the modal/drawer is visible */
  open: boolean
  /** Callback fired when the user closes the modal/drawer */
  onCancel: () => void
  /** Content to display inside the modal/drawer */
  children: ReactNode
  /** Optional footer content (only rendered on mobile) */
  footer?: ReactNode
  /** Modal width in pixels (desktop only, passed to AntD Modal) */
  width?: number
  /** Whether to destroy the component when hidden */
  destroyOnHidden?: boolean
}

/**
 * ResponsiveModal - Drop-in Modal replacement that becomes a full-screen
 * takeover below the md breakpoint (<768px) instead of a centered popup.
 *
 * ≥768px behavior is an unstyled pass-through to AntD's own Modal.
 * @param props - Component props
 * @param props.title - Title displayed in the modal header (desktop) or drawer header with back arrow (mobile)
 * @param props.open - Whether the modal/drawer is visible
 * @param props.onCancel - Callback fired when the user closes the modal/drawer
 * @param props.children - Content to display inside the modal/drawer
 * @param props.footer - Optional footer content (only rendered on mobile)
 * @param props.width - Modal width in pixels (desktop only, passed to AntD Modal)
 * @param props.destroyOnHidden - Whether to destroy the component when hidden
 * @returns A Modal on desktop/tablet, a full-screen Drawer on mobile
 */
export function ResponsiveModal({
  title,
  open,
  onCancel,
  children,
  footer,
  width,
  destroyOnHidden,
}: ResponsiveModalProps) {
  const { isMobile } = useIsMobile()
  const { t } = useTranslation('shared')

  // The children live in one detached container that is moved into whichever shell
  // (Modal or Drawer) is active, and are rendered through a portal at a fixed spot in
  // the React tree — so switching viewport width doesn't remount them and a half-filled
  // form keeps its state.
  const [container] = useState(() => document.createElement('div'))
  const [everOpened, setEverOpened] = useState(open)
  if (open && !everOpened) {
    setEverOpened(true)
  }
  const attachContainer = useCallback(
    (host: HTMLDivElement | null) => {
      host?.appendChild(container)
    },
    [container]
  )
  const shouldRenderChildren = open || (everOpened && !destroyOnHidden)
  const host = <div ref={attachContainer} />

  return (
    <>
      {isMobile ? (
        <Drawer
          placement="bottom"
          size="100%"
          open={open}
          onClose={onCancel}
          closable={false}
          destroyOnHidden={destroyOnHidden}
          styles={{ body: styles.drawerBody }}
        >
          <div style={styles.header}>
            <Button
              type="text"
              icon={<ArrowLeftOutlined />}
              onClick={onCancel}
              aria-label={t('common.back')}
            />
            <div style={styles.title}>{title}</div>
          </div>
          <div style={styles.content}>{host}</div>
          {footer && <div style={styles.footer}>{footer}</div>}
        </Drawer>
      ) : (
        <Modal
          title={title}
          open={open}
          onCancel={onCancel}
          footer={footer}
          width={width}
          destroyOnHidden={destroyOnHidden}
        >
          {host}
        </Modal>
      )}
      {shouldRenderChildren && createPortal(children, container)}
    </>
  )
}

export default ResponsiveModal
