import { Form, Switch, Typography } from 'antd'
import { useTranslation } from 'react-i18next'

const { Text } = Typography

interface SingleBlockSwitchProps {
  /** Whether the switch is on (drives the removal notice). */
  checked: boolean
  /** Number of saved block assignments that switching on would remove. */
  existingAssignmentCount: number
}

/**
 * Switch "draw all units in one block" with explanatory text and, while on,
 * a notice about the manual block assignments that get removed.
 * @param props - Component props.
 * @param props.checked - Whether the switch is on.
 * @param props.existingAssignmentCount - Saved assignments that would be removed.
 * @returns The form item.
 */
export function SingleBlockSwitch({ checked, existingAssignmentCount }: SingleBlockSwitchProps) {
  const { t } = useTranslation('shared')
  return (
    <Form.Item
      label={t('items.form.single_block_label')}
      name="raffle_as_single_block"
      valuePropName="checked"
      extra={
        <>
          <Text type="secondary">{t('items.form.single_block_help')}</Text>
          {checked && existingAssignmentCount > 0 && (
            <div>
              <Text type="warning">
                {t('items.form.single_block_remove_notice', { count: existingAssignmentCount })}
              </Text>
            </div>
          )}
        </>
      }
    >
      <Switch aria-label={t('items.form.single_block_label')} />
    </Form.Item>
  )
}

export default SingleBlockSwitch
