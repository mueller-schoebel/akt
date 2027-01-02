import { useRef, useState, type RefAttributes } from 'react'
import { Popconfirm, Tag, type ButtonProps } from 'antd'
import { TrophyOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { styles } from '../../WinningNumbersRenderer.styles'

/** Props for {@link RemovableNumber}. */
interface RemovableNumberProps {
  number: number
  year: number
  /** Called when the user confirms the removal. */
  onConfirm: () => void
}

/**
 * A winning number as a button that asks before removing it. The question opens
 * outside the tab order, so the focus is moved into it and back.
 * @param props - Component props.
 * @param props.number - The winning number.
 * @param props.year - Year of the number.
 * @param props.onConfirm - Called when the user confirms the removal.
 * @returns The button with its confirmation.
 */
export function RemovableNumber({ number, year, onConfirm }: RemovableNumberProps) {
  const { t } = useTranslation('shared')
  const [open, setOpen] = useState(false)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const cancelRef = useRef<HTMLButtonElement>(null)

  /**
   * Closes the question and returns the focus to the number.
   */
  const close = () => {
    setOpen(false)
    triggerRef.current?.focus()
  }

  /**
   * Closes the question on Escape.
   * @param event - The key event.
   */
  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (open && event.key === 'Escape') close()
  }

  // Typed apart: ButtonProps alone does not list the ref the button accepts.
  const cancelProps: ButtonProps & RefAttributes<HTMLButtonElement> = {
    ref: cancelRef,
    onKeyDown: handleKeyDown,
  }

  return (
    <Popconfirm
      open={open}
      onOpenChange={setOpen}
      afterOpenChange={(visible) => {
        if (visible) cancelRef.current?.focus()
      }}
      title={t('renderers.winning_numbers.remove_confirm_title')}
      description={t('renderers.winning_numbers.remove_confirm_desc', { number, year })}
      onConfirm={() => {
        close()
        onConfirm()
      }}
      onCancel={close}
      okText={t('common.yes')}
      cancelText={t('common.no')}
      okButtonProps={{ onKeyDown: handleKeyDown }}
      cancelButtonProps={cancelProps}
    >
      <button
        ref={triggerRef}
        type="button"
        style={styles.tagButton}
        aria-label={t('renderers.winning_numbers.remove_label', { number, year })}
      >
        <Tag color="gold" icon={<TrophyOutlined />} style={styles.container}>
          {number}
        </Tag>
      </button>
    </Popconfirm>
  )
}
