/**
 * WinningNumbersRenderer Component
 * Displays winning numbers as tags with delete action and inline add action
 */

import { useState, useRef, useEffect } from 'react'
import { Space, Tag, Typography, Input } from 'antd'
import { TrophyOutlined, PlusOutlined } from '@ant-design/icons'
import { useTranslation } from 'react-i18next'
import { styles } from './WinningNumbersRenderer.styles'
import { RemovableNumber } from './components'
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
  const addRef = useRef<HTMLButtonElement>(null)
  /** Set by the keyboard paths; leaving the field by Tab or mouse keeps the focus where it went. */
  const returnFocus = useRef(false)
  /** Keeps the blur that follows Enter or Escape from submitting. */
  const settled = useRef(false)

  useEffect(() => {
    if (!isAdding && returnFocus.current) {
      returnFocus.current = false
      addRef.current?.focus()
    }
  }, [isAdding])

  /**
   * Handles click on the add button to show the input.
   */
  const handleAddClick = () => {
    settled.current = false
    setIsAdding(true)
  }

  /**
   * Submits the new winning number.
   */
  const handleConfirm = async () => {
    if (settled.current) return
    settled.current = true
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
    settled.current = true
    returnFocus.current = true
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
          {/* Without onRemove (read-only users, AT-353) the number is plain text. */}
          {!onRemove ? (
            <Tag color="gold" icon={<TrophyOutlined />}>
              {wn.number}
            </Tag>
          ) : (
            <RemovableNumber
              number={wn.number}
              year={wn.year}
              onConfirm={() => {
                addRef.current?.focus()
                onRemove(wn.id)
              }}
            />
          )}
          <LateClaimTag claimedAt={wn.late_claimed_at} />
        </span>
      ))}

      {/* Keyed: Space keys by position otherwise, and a new number would remount the button. */}
      {onAdd && (
        <span key="add">
          {isAdding ? (
            <Input
              autoFocus
              type="text"
              size="small"
              style={styles.input}
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onBlur={handleConfirm}
              onPressEnter={() => {
                returnFocus.current = true
                void handleConfirm()
              }}
              onKeyDown={(e) => {
                if (e.key === 'Escape') {
                  handleCancel()
                }
              }}
              placeholder={t('renderers.winning_numbers.add_placeholder')}
              aria-label={t('renderers.winning_numbers.add_field_label')}
            />
          ) : (
            <button
              ref={addRef}
              type="button"
              style={styles.tagButton}
              onClick={handleAddClick}
              aria-label={t('renderers.winning_numbers.add_label')}
            >
              <Tag style={styles.addTag}>
                <PlusOutlined /> {t('common.add')}
              </Tag>
            </button>
          )}
        </span>
      )}
    </Space>
  )
}
