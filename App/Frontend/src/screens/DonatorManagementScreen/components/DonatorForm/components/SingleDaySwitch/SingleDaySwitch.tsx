import { Form, Switch, Typography } from 'antd'
import { useTranslation } from 'react-i18next'
import { useRemovableAssignments } from './hooks'
import type { Donator } from '@shared/types/donator'

const { Text } = Typography

interface SingleDaySwitchProps {
  /** The saved donor, or undefined while creating one (no prizes yet, so no notices). */
  donator?: Donator
}

/**
 * Switch "draw all prizes of this donor on one day" with explanatory text and,
 * once switched on, what happens to block assignments and to years with a draw.
 * @param props - Component props.
 * @param props.donator - The saved donor, if any.
 * @returns The form item.
 */
export function SingleDaySwitch({ donator }: SingleDaySwitchProps) {
  const { t } = useTranslation('shared')
  const checked: boolean = Form.useWatch('raffle_items_on_single_day') ?? false
  const switchingOn = checked && !!donator && !donator.raffle_items_on_single_day
  const count = useRemovableAssignments(switchingOn ? donator.id : undefined)
  return (
    <Form.Item
      label={t('donators.form.single_day_label')}
      name="raffle_items_on_single_day"
      valuePropName="checked"
      initialValue={false}
      extra={
        <>
          <Text type="secondary">{t('donators.form.single_day_help')}</Text>
          {switchingOn && count !== 0 && (
            <div>
              <Text type="warning">
                {count === undefined
                  ? t('donators.form.single_day_remove_notice')
                  : t('donators.form.single_day_remove_count', { count })}
              </Text>
            </div>
          )}
          {checked && donator && (
            <div>
              <Text type="warning">{t('donators.form.single_day_redraw_notice')}</Text>
            </div>
          )}
        </>
      }
    >
      <Switch aria-label={t('donators.form.single_day_label')} />
    </Form.Item>
  )
}
