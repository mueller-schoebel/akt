import { Tag } from 'antd'
import { TrophyOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { styles } from '../../WinningNumbersRenderer.styles'
import { FocusedPopconfirm } from '@components/FocusedPopconfirm'

/** Props for {@link RemovableNumber}. */
interface RemovableNumberProps {
  number: number
  year: number
  /** Called when the user confirms the removal. */
  onConfirm: () => void
}

/**
 * A winning number as a button that asks before removing it.
 * @param props - Component props.
 * @param props.number - The winning number.
 * @param props.year - Year of the number.
 * @param props.onConfirm - Called when the user confirms the removal.
 * @returns The button with its confirmation.
 */
export function RemovableNumber({ number, year, onConfirm }: RemovableNumberProps) {
  const { t } = useTranslation('shared')

  return (
    <FocusedPopconfirm
      title={t('renderers.winning_numbers.remove_confirm_title')}
      description={t('renderers.winning_numbers.remove_confirm_desc', { number, year })}
      onConfirm={onConfirm}
      okText={t('common.yes')}
      cancelText={t('common.no')}
    >
      <button
        type="button"
        style={styles.tagButton}
        aria-label={t('renderers.winning_numbers.remove_label', { number, year })}
      >
        <Tag color="gold" icon={<TrophyOutlined />} style={styles.container}>
          {number}
        </Tag>
      </button>
    </FocusedPopconfirm>
  )
}
