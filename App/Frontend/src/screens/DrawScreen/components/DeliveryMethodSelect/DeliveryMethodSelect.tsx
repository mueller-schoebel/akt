/**
 * DeliveryMethodSelect Component
 * Custom Select with ability to add new delivery methods
 */

import { useState } from 'react'
import { Select } from 'antd'
import { useTranslation } from 'react-i18next'
import { DELIVERY_METHOD_SHIPPING, DELIVERY_METHOD_PICKUP } from '@shared/constants/app'
import { styles } from './DeliveryMethodSelect.styles'

interface DeliveryMethodSelectProps {
  value: string | null | undefined
  options: string[]
  onSave: (value: string) => Promise<void>
  disabled?: boolean
}

/**
 * Renders a searchable select component for delivery methods with custom option creation
 * Allows users to select from existing options or add new ones
 * @param root0 - Component props
 * @param root0.value - Currently selected delivery method value
 * @param root0.options - List of available delivery method options
 * @param root0.onSave - Async callback when a delivery method is selected
 * @param root0.disabled - Whether the select is disabled
 * @returns React element rendering the delivery method select
 */
export function DeliveryMethodSelect({
  value,
  options,
  onSave,
  disabled,
}: DeliveryMethodSelectProps) {
  const { t } = useTranslation('shared')
  const [searchValue, setSearchValue] = useState('')
  const [saving, setSaving] = useState(false)
  const [open, setOpen] = useState(false)

  /**
   * Handles delivery method selection
   * @param newValue - The selected delivery method value
   * @returns Promise that resolves when save operation completes
   */
  const handleSelect = async (newValue: string) => {
    if (!newValue.trim()) return

    setSaving(true)
    setOpen(false)
    try {
      await onSave(newValue.trim())
      setSearchValue('')
    } finally {
      setSaving(false)
    }
  }

  /**
   * Adds a custom delivery method from the search input
   */
  const handleAddCustom = () => {
    if (searchValue.trim()) {
      handleSelect(searchValue.trim())
    }
  }

  return (
    <Select
      aria-label={t('draw.results.col_delivery_method')}
      value={value}
      onChange={handleSelect}
      open={open}
      onOpenChange={setOpen}
      loading={saving}
      disabled={disabled || saving}
      style={styles.select}
      showSearch
      searchValue={searchValue}
      onSearch={setSearchValue}
      placeholder={t('draw.shipping_select_placeholder')}
      filterOption={(input, option) => {
        if (!input) return true
        const optionLabel = typeof option?.label === 'string' ? option.label : ''
        return optionLabel.toLowerCase().includes(input.toLowerCase())
      }}
      popupRender={(menu) => (
        <>
          {menu}
          {searchValue && searchValue.trim() && !options.includes(searchValue.trim()) && (
            <>
              <div style={styles.divider} />
              <div
                style={styles.customOption}
                onMouseDown={(e) => e.preventDefault()}
                onClick={handleAddCustom}
              >
                {t('draw.shipping_select_add_new', { value: searchValue })}
              </div>
            </>
          )}
        </>
      )}
    >
      {options.map((opt) => {
        const label =
          opt === DELIVERY_METHOD_SHIPPING
            ? t('draw.delivery_methods.shipping')
            : opt === DELIVERY_METHOD_PICKUP
              ? t('draw.delivery_methods.pickup')
              : opt
        return (
          <Select.Option key={opt} value={opt} label={label}>
            {label}
          </Select.Option>
        )
      })}
    </Select>
  )
}
