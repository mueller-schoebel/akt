import { InputNumber, Select, Space, Typography } from 'antd'
import { HelpTooltip } from '@components/HelpTooltip'
import { useTranslation } from 'react-i18next'

type Mode = 'default' | 'custom' | 'never'

/** Props of {@link RetentionField}. */
export interface RetentionFieldProps {
  /** Field label, also used as accessible name prefix. */
  label: string
  /** Stored value: `null` = platform default, `0` = never, otherwise months. */
  value: number | null
  /** Platform default in months (shown in the "default" option). */
  defaultMonths: number
  /** Smallest allowed custom value in months. */
  min: number
  /** Largest allowed custom value in months. */
  max: number
  /** Locks the field, e.g. while its value is being saved. */
  disabled?: boolean
  /** Called with the new stored value. */
  onChange: (value: number | null) => void
}

/**
 * Picks one retention period: platform default, never, or a custom number of months.
 * @param props - Component props.
 * @param props.label - Field label.
 * @param props.value - Stored value (`null` default, `0` never, else months).
 * @param props.defaultMonths - Platform default in months.
 * @param props.min - Smallest custom value.
 * @param props.max - Largest custom value.
 * @param props.disabled - Locks the field.
 * @param props.onChange - Called with the new stored value.
 * @returns React element.
 */
export function RetentionField({
  label,
  value,
  defaultMonths,
  min,
  max,
  disabled = false,
  onChange,
}: RetentionFieldProps) {
  const { t } = useTranslation('shared')
  const mode: Mode = value === null ? 'default' : value === 0 ? 'never' : 'custom'

  /**
   * Switches the mode and derives the stored value from it.
   * @param next - The selected mode.
   */
  const handleMode = (next: Mode) => {
    if (next === 'default') onChange(null)
    else if (next === 'never') onChange(0)
    else onChange(Math.min(max, Math.max(min, defaultMonths)))
  }

  return (
    <Space orientation="vertical" size={4}>
      <Space size={4}>
        <Typography.Text strong>{label}</Typography.Text>
        <HelpTooltip helpKey="help.organization.retentionPeriod" />
      </Space>
      <Space wrap>
        <Select
          value={mode}
          onChange={handleMode}
          disabled={disabled}
          style={{ minWidth: 260 }}
          aria-label={label}
          options={[
            {
              value: 'default',
              label: t('settings.retention.mode_default', { months: defaultMonths }),
            },
            { value: 'custom', label: t('settings.retention.mode_custom') },
            { value: 'never', label: t('settings.retention.mode_never') },
          ]}
        />
        {mode === 'custom' && (
          <InputNumber
            min={min}
            max={max}
            precision={0}
            value={value}
            disabled={disabled}
            onChange={(months) => months !== null && onChange(months)}
            addonAfter={t('settings.retention.months_unit')}
            aria-label={`${label} ${t('settings.retention.months_unit')}`}
          />
        )}
      </Space>
    </Space>
  )
}
