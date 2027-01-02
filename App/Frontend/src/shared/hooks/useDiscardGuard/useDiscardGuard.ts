import { useCallback, useEffect, useRef } from 'react'
import { App } from 'antd'
import { useTranslation } from 'react-i18next'

/** Parameters of {@link useDiscardGuard}. */
export interface UseDiscardGuardParams {
  /** Whether the dialog is open */
  open: boolean
  /** Closes the dialog and drops the input */
  onDiscard: () => void
  /** Input the dialog holds outside `markDirty`, e.g. a chosen file */
  dirty?: boolean
}

/**
 * Asks before a dialog with changed input is closed. Give `requestClose` to every way of
 * dismissing it (Escape, click outside, close and cancel buttons); saving closes the dialog
 * without it. Needs antd's `<App>` around the dialog.
 * @param params - Hook parameters.
 * @param params.open - Whether the dialog is open.
 * @param params.onDiscard - Closes the dialog and drops the input.
 * @param params.dirty - Input held outside `markDirty`.
 * @returns `markDirty` for user changes and `requestClose` for dismissals.
 */
export function useDiscardGuard({ open, onDiscard, dirty = false }: UseDiscardGuardParams) {
  const { t } = useTranslation('shared')
  const { modal } = App.useApp()
  const changed = useRef(false)
  const asking = useRef(false)

  useEffect(() => {
    if (!open) changed.current = false
  }, [open])

  const markDirty = useCallback(() => {
    changed.current = true
  }, [])

  /** Closes at once, or asks first when there is input to lose. */
  const requestClose = () => {
    if (!changed.current && !dirty) {
      onDiscard()
      return
    }
    if (asking.current) return
    asking.current = true
    modal.confirm({
      title: t('discard_changes.title'),
      content: t('discard_changes.content'),
      okText: t('discard_changes.discard'),
      cancelText: t('discard_changes.keep_editing'),
      okButtonProps: { danger: true },
      autoFocusButton: 'cancel',
      /** Drops the input and closes. */
      onOk: () => {
        asking.current = false
        changed.current = false
        onDiscard()
      },
      /** Back to the dialog. */
      onCancel: () => {
        asking.current = false
      },
    })
  }

  return { markDirty, requestClose }
}
