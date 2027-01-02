import type { TFunction } from 'i18next'
import { OverwriteConfirmModal } from '../OverwriteConfirmModal'
import { StartDrawConfirmModal } from '../StartDrawConfirmModal'

interface DrawConfirmModalsProps {
  year: number
  executing: boolean
  showForceConfirm: boolean
  showStartConfirm: boolean
  onConfirmForce: () => void
  onCancelForce: () => void
  onConfirmStart: () => void
  onCancelStart: () => void
  t: TFunction
}

/**
 * DrawConfirmModals - Bundles the two draw-execution confirm dialogs (start, overwrite).
 * @param props - Component props.
 * @returns React element.
 */
export function DrawConfirmModals(props: DrawConfirmModalsProps) {
  const {
    year,
    executing,
    showForceConfirm,
    showStartConfirm,
    onConfirmForce,
    onCancelForce,
    onConfirmStart,
    onCancelStart,
    t,
  } = props

  return (
    <>
      <OverwriteConfirmModal
        open={showForceConfirm}
        year={year}
        executing={executing}
        onOk={onConfirmForce}
        onCancel={onCancelForce}
        t={t}
      />
      <StartDrawConfirmModal
        open={showStartConfirm}
        executing={executing}
        year={year}
        onOk={onConfirmStart}
        onCancel={onCancelStart}
        t={t}
      />
    </>
  )
}

export default DrawConfirmModals
