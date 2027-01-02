import { useState } from 'react'
import { Spin } from 'antd'
import type { PopconfirmProps } from 'antd'
import { useTranslation } from 'react-i18next'
import * as styles from './DeleteConfirm.styles'
import { FocusedPopconfirm } from '@components/FocusedPopconfirm'

/** What a delete does: fixed text, or loaded when the confirmation opens. */
type DeleteConsequence = string | (() => Promise<string>)

/** The record a delete confirmation is about. */
export interface DeleteDescription {
  /** Name shown in the title */
  name: string
  /** What the delete does; must not reject when loaded */
  consequence: DeleteConsequence
}

/** Props for {@link DeleteConfirm}; other props reach the Popconfirm (tooltip wrappers). */
export interface DeleteConfirmProps
  extends Omit<PopconfirmProps, 'title' | 'description' | 'onConfirm'> {
  /** Translated kind of record, e.g. "Customer" */
  entity: string
  /** Name of the record */
  name?: string
  /** What the delete does; defaults to the note that it cannot be undone */
  consequence?: DeleteConsequence
  /** Called when the user confirms */
  onConfirm: () => void
}

/**
 * Delete confirmation naming the record and what deleting it does.
 * @param props - Component props.
 * @param props.entity - Translated kind of record.
 * @param props.name - Name of the record.
 * @param props.consequence - What the delete does, or how to load it.
 * @param props.onConfirm - Called when the user confirms.
 * @param props.onOpenChange - Passed on after loading starts.
 * @param props.children - The delete button.
 * @returns The trigger element wrapped in a confirmation popover.
 */
export function DeleteConfirm({
  entity,
  name,
  consequence,
  onConfirm,
  onOpenChange,
  children,
  ...popconfirmProps
}: DeleteConfirmProps) {
  const { t } = useTranslation('shared')
  const [loaded, setLoaded] = useState<string>()
  const text = typeof consequence === 'function' ? loaded : consequence

  /**
   * Loads the consequence anew each time the popover opens.
   * @param args - Open state and the triggering event.
   */
  const handleOpenChange: NonNullable<PopconfirmProps['onOpenChange']> = (...args) => {
    if (args[0] && typeof consequence === 'function') {
      setLoaded(undefined)
      void consequence().then(setLoaded)
    }
    onOpenChange?.(...args)
  }

  return (
    <FocusedPopconfirm
      {...popconfirmProps}
      title={
        name
          ? t('entity_list.delete_named_title', { entity, name })
          : t('entity_list.delete_confirm_title', { entity })
      }
      description={
        <div style={styles.description}>
          {typeof consequence === 'function'
            ? (text ?? <Spin size="small" />)
            : (text ?? t('delete_consequences.irreversible'))}
        </div>
      }
      onOpenChange={handleOpenChange}
      onConfirm={onConfirm}
      okText={t('entity_list.yes')}
      cancelText={t('entity_list.no')}
      okButtonProps={{ danger: true, disabled: typeof consequence === 'function' && !text }}
    >
      {children}
    </FocusedPopconfirm>
  )
}
