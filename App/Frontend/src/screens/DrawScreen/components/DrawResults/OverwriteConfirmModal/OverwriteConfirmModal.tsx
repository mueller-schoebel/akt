import { Modal } from 'antd'
import type { TFunction } from 'i18next'
import { HelpTooltip } from '@components/HelpTooltip'

interface OverwriteConfirmModalProps {
  open: boolean
  year: number
  executing: boolean
  onOk: () => void
  onCancel: () => void
  t: TFunction
}

/**
 * OverwriteConfirmModal - Modal dialog to confirm drawing overwrite.
 * @param props - Component props.
 * @returns React element.
 */
export function OverwriteConfirmModal(props: OverwriteConfirmModalProps) {
  const { open, year, executing, onOk, onCancel, t } = props
  return (
    <Modal
      title={t('draw.results.overwrite_modal_title', { year })}
      open={open}
      onOk={onOk}
      onCancel={onCancel}
      okText={t('draw.results.overwrite_modal_ok')}
      cancelText={t('draw.results.overwrite_modal_cancel')}
      okButtonProps={{ danger: true, loading: executing }}
    >
      <p>{t('draw.results.overwrite_modal_desc1')}</p>
      <p>
        {t('draw.results.overwrite_modal_desc2')} <HelpTooltip helpKey="help.draw.reexecute" />
      </p>
    </Modal>
  )
}

export default OverwriteConfirmModal
