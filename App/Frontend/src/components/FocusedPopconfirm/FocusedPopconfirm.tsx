import { useRef, useState, type RefAttributes } from 'react'
import { Popconfirm, type ButtonProps, type PopconfirmProps } from 'antd'

/**
 * A Popconfirm that takes the keyboard focus (#265). The question opens outside the tab
 * order, so the focus moves to "No" and, after answering or Escape, back to the trigger.
 * @param props - Props of the Popconfirm; what is listed below is extended, not replaced.
 * @returns The trigger element wrapped in a confirmation popover.
 */
export function FocusedPopconfirm(props: PopconfirmProps) {
  const {
    open: controlledOpen,
    onOpenChange,
    afterOpenChange,
    onConfirm,
    onCancel,
    okButtonProps,
    cancelButtonProps,
    ...popconfirmProps
  } = props
  const [ownOpen, setOwnOpen] = useState(false)
  const open = controlledOpen ?? ownOpen
  const triggerRef = useRef<HTMLElement | null>(null)
  const cancelRef = useRef<HTMLButtonElement>(null)

  /**
   * Opens or closes the question and remembers what opened it.
   * @param args - Open state and the triggering event.
   */
  const handleOpenChange: NonNullable<PopconfirmProps['onOpenChange']> = (...args) => {
    if (args[0]) triggerRef.current = document.activeElement as HTMLElement | null
    setOwnOpen(args[0])
    onOpenChange?.(...args)
  }

  /** Returns the focus to the element that opened the question. */
  const returnFocus = () => {
    triggerRef.current?.focus()
  }

  /**
   * Closes on Escape, and only the question: a dialog around it stays open.
   * @param event - The key event.
   */
  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (!open || event.key !== 'Escape') return
    event.stopPropagation()
    handleOpenChange(false)
    returnFocus()
  }

  // Typed apart: ButtonProps alone does not list the ref the button accepts.
  const cancelProps: ButtonProps & RefAttributes<HTMLButtonElement> = {
    ...cancelButtonProps,
    ref: cancelRef,
    onKeyDown: handleKeyDown,
  }

  return (
    <Popconfirm
      // Inside a dialog or drawer the question has to be part of it: their focus trap would
      // pull the focus back out of a popup on the page.
      getPopupContainer={(trigger) =>
        trigger.closest<HTMLElement>('.ant-modal-container, .ant-drawer-section') ?? document.body
      }
      {...popconfirmProps}
      open={open}
      onOpenChange={handleOpenChange}
      afterOpenChange={(visible) => {
        // Deferred: this is a lifecycle callback, and the blur of the trigger renders.
        if (visible) setTimeout(() => cancelRef.current?.focus())
        afterOpenChange?.(visible)
      }}
      // Before the handler, so that it can still move the focus elsewhere.
      onConfirm={(event) => {
        returnFocus()
        return onConfirm?.(event)
      }}
      onCancel={(event) => {
        returnFocus()
        onCancel?.(event)
      }}
      okButtonProps={{ ...okButtonProps, onKeyDown: handleKeyDown }}
      cancelButtonProps={cancelProps}
    />
  )
}
