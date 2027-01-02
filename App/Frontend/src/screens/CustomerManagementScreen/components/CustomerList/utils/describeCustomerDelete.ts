import type { TFunction } from 'i18next'
import type { DeleteDescription } from '@components/DeleteConfirm'
import customerService from '@shared/services/customer/customerService'
import type { Customer } from '@shared/types'

/**
 * Names the customer and asks the backend what deleting it would do. The list only knows
 * the selected year's numbers, and the decision depends on all years.
 * @param customer - The customer to delete.
 * @param t - Translation function.
 * @returns The description for the delete confirmation.
 */
export function describeCustomerDelete(customer: Customer, t: TFunction): DeleteDescription {
  return {
    name: `${customer.first_name} ${customer.last_name}`,
    /**
     * Loads the preview; never rejects.
     * @returns The consequence text.
     */
    consequence: async () => {
      try {
        const { outcome, open_prizes: count } = await customerService.getDeletionPreview(customer.id)
        if (outcome === 'deleted') return t('delete_consequences.customer_deleted')
        const anonymized = t('delete_consequences.customer_anonymized')
        if (count === 0) return anonymized
        return `${t('delete_consequences.customer_open_prizes', { count })} ${anonymized}`
      } catch {
        return t('delete_consequences.customer_unknown')
      }
    },
  }
}
