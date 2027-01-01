/**
 * NotesCell Component - Renders click-to-edit notes textarea for draw assignments
 * Manages its own editing state for the multi-step edit flow
 */

import { useState } from 'react'
import { Button, Input, Space } from 'antd'
import { useTranslation } from 'react-i18next'
import { HelpTooltip } from '@components/HelpTooltip'
import { styles } from './NotesCell.styles'

const { TextArea } = Input

interface NotesCellProps {
  /**
   * Current notes value
   */
  value: string | null | undefined
  /**
   * Callback when notes are saved
   */
  onSave: (value: string) => Promise<void>
  /**
   * Whether the save operation is in progress
   */
  isLoading: boolean
}

/**
 * NotesCell - Renders a click-to-edit textarea for notes
 * Manages internal editing state and provides save/cancel buttons
 * @param root0 - Component props
 * @param root0.value - Current notes value
 * @param root0.onSave - Async callback when notes are saved
 * @param root0.isLoading - Whether a save operation is in progress
 * @returns React element rendering the notes cell
 */
export function NotesCell({ value, onSave, isLoading }: NotesCellProps) {
  const { t } = useTranslation('shared')
  const [editing, setEditing] = useState(false)
  const [currentValue, setCurrentValue] = useState<string | null | undefined>(value)

  /**
   * Saves the edited notes and closes the editor
   * @returns Promise that resolves when save operation completes
   */
  const handleSave = async () => {
    await onSave(currentValue || '')
    setEditing(false)
  }

  /**
   * Cancels editing and reverts to the original value
   */
  const handleCancel = () => {
    setCurrentValue(value)
    setEditing(false)
  }

  if (editing) {
    return (
      <Space orientation="vertical" style={styles.container} size="small">
        <TextArea
          value={currentValue || ''}
          onChange={(e) => setCurrentValue(e.target.value)}
          rows={2}
          placeholder={t('draw.results.notes_placeholder')}
          autoFocus
          disabled={isLoading}
        />
        <Space>
          <Button size="small" type="primary" onClick={handleSave} loading={isLoading}>
            {t('draw.results.notes_save')}
          </Button>
          <Button size="small" onClick={handleCancel} disabled={isLoading}>
            {t('draw.results.notes_cancel')}
          </Button>
          <HelpTooltip helpKey="help.draw.notes" />
        </Space>
      </Space>
    )
  }

  return (
    <div onClick={() => setEditing(true)} style={styles.editableDisplay}>
      {value || <span style={styles.placeholderText}>{t('draw.results.notes_click_to_edit')}</span>}
    </div>
  )
}
