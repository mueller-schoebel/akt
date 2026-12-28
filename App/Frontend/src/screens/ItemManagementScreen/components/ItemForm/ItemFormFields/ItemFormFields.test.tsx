/**
 * ItemFormFields.test.tsx
 * Tests for ItemFormFields component
 */

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { Form } from 'antd'
import { ItemFormFields } from './ItemFormFields'
import type { TFunction } from 'i18next'
import userEvent from '@testing-library/user-event'
import i18n from '@shared/i18n/i18n'

/**
 * Hovers an element and waits until a tooltip with the given text is shown.
 * @param el - Element to hover.
 * @param text - Expected tooltip text.
 */
async function expectHelpOnHover(el: HTMLElement, text: string) {
  await userEvent.hover(el)
  await waitFor(() =>
    expect(screen.getAllByRole('tooltip').some((tip) => tip.textContent?.includes(text))).toBe(true)
  )
}

// Mock translation function
const mockT = ((key: string) => key) as unknown as TFunction

const defaultProps = {
  donators: [],
  handleQuantityChange: vi.fn(),
  onCreateDonatorClick: vi.fn(),
  t: mockT,
  currency: 'EUR',
}

/**
 * Renders the form fields with a unit price preset, for the given currency.
 * @param currency - ISO 4217 currency code of the organization.
 * @returns The rendered price input container and its input element.
 */
function renderUnitPrice(currency: string) {
  const { container } = render(
    <Form initialValues={{ unit_price: 9 }}>
      <ItemFormFields {...defaultProps} currency={currency} />
    </Form>
  )
  const input = container.querySelector('#unit_price') as HTMLInputElement
  const wrapper = input.closest('.ant-input-number') as HTMLElement
  return { input, wrapper }
}

describe('ItemFormFields', () => {
  afterEach(async () => {
    await i18n.changeLanguage('de')
  })

  it('shows EUR as "9,00 €" with the symbol after the amount in German', async () => {
    await i18n.changeLanguage('de')
    const { input, wrapper } = renderUnitPrice('EUR')
    expect(input.value).toBe('9,00')
    expect(wrapper.querySelector('.ant-input-number-suffix')?.textContent).toBe('€')
    expect(wrapper.querySelector('.ant-input-number-prefix')).toBeNull()
  })

  it('keeps the EUR format in an English UI: format follows the currency, not the language', async () => {
    await i18n.changeLanguage('en')
    const { input, wrapper } = renderUnitPrice('EUR')
    expect(input.value).toBe('9,00')
    expect(wrapper.querySelector('.ant-input-number-suffix')?.textContent).toBe('€')
  })

  it('shows USD as "$9.00" with the symbol before the amount', () => {
    const { input, wrapper } = renderUnitPrice('USD')
    expect(input.value).toBe('9.00')
    expect(wrapper.querySelector('.ant-input-number-prefix')?.textContent).toBe('$')
    expect(wrapper.querySelector('.ant-input-number-suffix')).toBeNull()
  })
})

describe('ItemFormFields help tooltips', () => {
  it.each([
    [0, 'help.items.quantity'],
    [1, 'help.items.donator'],
    [2, 'help.items.raffleStart'],
    [3, 'help.items.raffleEnd'],
    [4, 'help.items.unitPrice'],
  ])('shows help #%i (%s) on hover', async (index, key) => {
    render(
      <Form>
        <ItemFormFields {...defaultProps} />
      </Form>
    )
    const helpButtons = screen.getAllByRole('button', { name: 'Hilfe' })
    expect(helpButtons).toHaveLength(5)
    await expectHelpOnHover(helpButtons[index], i18n.t(key))
  })
})
