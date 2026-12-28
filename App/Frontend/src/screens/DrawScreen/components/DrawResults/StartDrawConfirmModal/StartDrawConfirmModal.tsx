import { Modal } from 'antd'
import type { TFunction } from 'i18next'

interface StartDrawConfirmModalProps {
  open: boolean
  executing: boolean
  year: number
  onOk: () => void
  onCancel: () => void
  t: TFunction
}

/**
 * StartDrawConfirmModal - Modal dialog to confirm starting the first draw of a year.
 * @param props - Component props.
 * @returns React element.
 */
export function StartDrawConfirmModal(props: StartDrawConfirmModalProps) {
  const { open, executing, year, onOk, onCancel, t } = props
  return (
    <Modal
      title={t('draw.results.start_modal_title')}
      open={open}
      onOk={onOk}
      onCancel={onCancel}
      okText={t('draw.results.start_modal_ok')}
      cancelText={t('draw.results.start_modal_cancel')}
      okButtonProps={{ loading: executing }}
    >
      <p>{t('draw.results.start_modal_desc', { year })}</p>
    </Modal>
  )
}

export default StartDrawConfirmModal
