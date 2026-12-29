/**
 * WinningNumbersRenderer Component
 * Displays winning numbers as tags with delete action and inline add action
 */

import { useState, useRef } from 'react'
import { Space, Tag, Typography, Popconfirm, Input } from 'antd'
import type { InputRef } from 'antd'
import { TrophyOutlined, PlusOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { styles } from './WinningNumbersRenderer.styles'
import { theme } from '@shared/styles'
import { LateClaimTag } from '../../LateClaimTag'

const { Text } = Typography

/**
 * Winning number object
 * id - Unique identifier for the winning number record
 * number - The winning number value
 * year - Year the number was won
 * late_claimed_at - When the number was claimed after the year's draw, if it was
 */
export interface WinningNumber {
  id: number
  number: number
  year: number
  late_claimed_at?: string | null
}

/**
 * Props for WinningNumbersRenderer component
 * winningNumbers - Array of winning numbers to display
 * onRemove - Callback function when a winning number is removed
 * onAdd - Callback function when a winning number is added inline
 */
export interface WinningNumbersRendererProps {
  winningNumbers?: WinningNumber[] | null
  onRemove?: (id: number) => void
  onAdd?: (number: number) => Promise<void>
}

/**
 * WinningNumbersRenderer Component
 *
 * Displays winning numbers as tags with optional delete confirmation action.
 * Also supports inline addition of new winning numbers.
 * @param props - Component props
 * @param props.winningNumbers - Array of winning numbers to display as tags
 * @param props.onRemove - Callback function when user confirms removal of a number
 * @param props.onAdd - Callback function when user adds a new number inline
 * @returns Tag list with winning numbers and inline add button
 */
export function WinningNumbersRenderer({
  winningNumbers,
  onRemove,
  onAdd,
}: WinningNumbersRendererProps) {
  const { t } = useTranslation('shared')
  const [isAdding, setIsAdding] = useState(false)
  const [inputValue, setInputValue] = useState('')
  const inputRef = useRef<InputRef>(null)

  /**
   * Handles click on add tag to show input and focus it.
   */
  const handleAddClick = () => {
    setIsAdding(true)
    setTimeout(() => {
      inputRef.current?.focus()
    }, 50)
  }

  /**
   * Submits the new winning number.
   */
  const handleConfirm = async () => {
    const num = parseInt(inputValue.trim(), 10)
    if (!isNaN(num) && num > 0) {
      try {
        if (onAdd) {
          await onAdd(num)
        }
      } catch {
        // Handled by parent
      }
    }
    setIsAdding(false)
    setInputValue('')
  }

  /**
   * Cancels the add inline input.
   */
  const handleCancel = () => {
    setIsAdding(false)
    setInputValue('')
  }

  const hasNumbers = winningNumbers && winningNumbers.length > 0

  if (!hasNumbers && !onAdd) {
    return <Text type="secondary">{t('renderers.winning_numbers.empty')}</Text>
  }

  return (
    <Space size="small" wrap>
      {winningNumbers?.map((wn) => (
        <span key={wn.id}>
          {/* Without onRemove (read-only users, AT-353) the tag isn't clickable. */}
          {!onRemove ? (
            <Tag color="gold" icon={<TrophyOutlined />} style={styles.container}>
              {wn.number}
            </Tag>
          ) : (
            <Popconfirm
              title={t('renderers.winning_numbers.remove_confirm_title')}
              description={t('renderers.winning_numbers.remove_confirm_desc', {
                number: wn.number,
                year: wn.year,
              })}
              onConfirm={() => onRemove(wn.id)}
              okText={t('common.yes')}
              cancelText={t('common.no')}
            >
              <Tag color="gold" icon={<TrophyOutlined />} style={styles.container}>
                {wn.number}
              </Tag>
            </Popconfirm>
          )}
          <LateClaimTag claimedAt={wn.late_claimed_at} />
        </span>
      ))}

      {onAdd &&
        (isAdding ? (
          <Input
            ref={inputRef}
            type="text"
            size="small"
            style={{ width: 100 }}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onBlur={handleConfirm}
            onPressEnter={handleConfirm}
            onKeyDown={(e) => {
              if (e.key === 'Escape') {
                handleCancel()
              }
            }}
            placeholder="Nummer..."
          />
        ) : (
          <Tag
            onClick={handleAddClick}
            style={{ borderStyle: 'dashed', cursor: 'pointer', background: theme.colors.surfaceSubtle }}
          >
            <PlusOutlined /> {t('common.add')}
          </Tag>
        ))}
    </Space>
  )
}
