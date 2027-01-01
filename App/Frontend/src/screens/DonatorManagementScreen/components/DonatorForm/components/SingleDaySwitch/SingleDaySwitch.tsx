import { Form, Switch, Typography } from 'antd'
import { useTranslation } from 'react-i18next'

const { Text } = Typography

interface SingleDaySwitchProps {
  /** Whether switching on can remove block assignments (existing donor, switch saved as off). */
  mayRemoveAssignments: boolean
}

/**
 * Switch "draw all prizes of this donor on one day" with explanatory text and,
 * once switched on, a warning about the block assignments that get removed.
 * @param props - Component props.
 * @param props.mayRemoveAssignments - Whether switching on can remove block assignments.
 * @returns The form item.
 */
export function SingleDaySwitch({ mayRemoveAssignments }: SingleDaySwitchProps) {
  const { t } = useTranslation('shared')
  const checked: boolean = Form.useWatch('raffle_items_on_single_day') ?? false
  return (
    <Form.Item
      label={t('donators.form.single_day_label')}
      name="raffle_items_on_single_day"
      valuePropName="checked"
      initialValue={false}
      extra={
        <>
          <Text type="secondary">{t('donators.form.single_day_help')}</Text>
          {checked && mayRemoveAssignments && (
            <div>
              <Text type="warning">{t('donators.form.single_day_remove_notice')}</Text>
            </div>
          )}
        </>
      }
    >
      <Switch aria-label={t('donators.form.single_day_label')} />
    </Form.Item>
  )
}
