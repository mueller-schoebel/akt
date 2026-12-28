/**
 * DeliveryMethodCell Component - Renders delivery method select for draw assignments
 * Wraps DeliveryMethodSelect with a stateless interface
 */

import { DeliveryMethodSelect } from '../../DeliveryMethodSelect'

interface DeliveryMethodCellProps {
  /**
   * Current delivery method value
   */
  value: string | null | undefined
  /**
   * Available delivery method options
   */
  options: string[]
  /**
   * Callback when delivery method changes
   */
  onSave: (value: string) => Promise<void>
  /**
   * Whether the save operation is in progress
   */
  isLoading: boolean
}

/**
 * DeliveryMethodCell - Renders a DeliveryMethodSelect component
 * Changes are saved immediately on selection
 * @param root0 - Component props
 * @param root0.value - Currently selected delivery method value
 * @param root0.options - List of available delivery method options
 * @param root0.onSave - Async callback when delivery method is saved
 * @param root0.isLoading - Whether a save operation is in progress
 * @returns React element rendering the delivery method cell
 */
export function DeliveryMethodCell({ value, options, onSave, isLoading }: DeliveryMethodCellProps) {
  /**
   * Handles saving the selected delivery method
   * @param newValue - The delivery method value to save
   * @returns Promise that resolves when save operation completes
   */
  const handleSave = async (newValue: string) => {
    await onSave(newValue)
  }

  return (
    <DeliveryMethodSelect
      value={value}
      options={options}
      onSave={handleSave}
      disabled={isLoading}
    />
  )
}
