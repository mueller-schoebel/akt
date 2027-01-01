import { Form } from 'antd'
import type { FormInstance } from 'antd'
import type { Donator } from '@shared/types/donator'
import type { Item } from '@shared/types/item'

/**
 * Tells whether the currently selected donor has all prizes drawn on one day.
 * Then the donor's switch takes precedence and block assignments are locked.
 * @param form - The item form.
 * @param donators - The loaded donors.
 * @param item - The edited item; its donor is used until the donors are loaded.
 * @returns True while the selected donor's switch is on.
 */
export function useDonatorSingleDay(
  form: FormInstance,
  donators: Donator[],
  item: Item | undefined
): boolean {
  const donatorId: number | undefined = Form.useWatch('donator_id', form)
  const selected = [...donators, item?.donator].find((d) => d && d.id === donatorId)
  return selected?.raffle_items_on_single_day ?? false
}
