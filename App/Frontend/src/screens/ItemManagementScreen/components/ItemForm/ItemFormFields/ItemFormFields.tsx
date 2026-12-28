import { Form, Input, InputNumber, Select, Row, Col, Button, Divider, Space } from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import type { Donator } from '@shared/types/donator'
import { DonatorLogoAvatar } from '@shared/components/DonatorLogoAvatar'
import { HelpTooltip } from '@components/HelpTooltip'
import { useCurrencyPriceFormat } from '../hooks'
import * as styles from '../ItemForm.styles'

const { TextArea } = Input

/** Info icons explaining the item fields (keys stay literal for the help-key checks). */
const help = {
  quantity: <HelpTooltip helpKey="help.items.quantity" />,
  donator: <HelpTooltip helpKey="help.items.donator" />,
  raffleStart: <HelpTooltip helpKey="help.items.raffleStart" />,
  raffleEnd: <HelpTooltip helpKey="help.items.raffleEnd" />,
  unitPrice: <HelpTooltip helpKey="help.items.unitPrice" />,
}

interface ItemFormFieldsProps {
  donators: Donator[]
  handleQuantityChange: (value: number | null) => void
  onCreateDonatorClick: () => void
  t: TFunction
  currency: string
}

/**
 * ItemFormFields - Presentation component for basic item input fields.
 * @param props - Component props.
 * @returns React element.
 */
export function ItemFormFields(props: ItemFormFieldsProps) {
  const { donators, handleQuantityChange, onCreateDonatorClick, t, currency } = props
  const { symbol, symbolPosition, decimalSeparator, parsePrice, formatPrice } =
    useCurrencyPriceFormat(currency)

  return (
    <>
      <Row gutter={16}>
        <Col span={24}>
          <Form.Item
            label={t('items.form.name_label')}
            name="name"
            rules={[
              { required: true, message: t('items.form.name_required') },
              { max: 200, message: t('items.form.name_max') },
            ]}
          >
            <Input placeholder={t('items.form.name_placeholder')} />
          </Form.Item>
        </Col>
      </Row>

      <Row gutter={16}>
        <Col xs={24} sm={12}>
          <Form.Item
            label={
              <>
                {t('items.form.quantity_label')} {help.quantity}
              </>
            }
            name="quantity"
            rules={[{ required: true, message: t('items.form.quantity_required') }]}
          >
            <InputNumber min={1} style={styles.fullWidthField} onChange={handleQuantityChange} />
          </Form.Item>
        </Col>
        <Col xs={24} sm={12}>
          <Form.Item
            label={
              <>
                {t('items.form.donator_label')} {help.donator}
              </>
            }
            name="donator_id"
            rules={[{ required: true, message: t('items.form.donator_required') }]}
          >
            <Select
              showSearch
              filterOption={function (input, option) {
                const donator = donators.find((d) => d.id === option?.value)
                return (donator?.name ?? '').toLowerCase().includes(input.toLowerCase())
              }}
              placeholder={t('items.form.donator_placeholder')}
              popupRender={function (menu) {
                return (
                  <>
                    {menu}
                    <Divider style={styles.donatorSelectDivider} />
                    <Button
                      type="text"
                      icon={<PlusOutlined />}
                      block
                      onClick={onCreateDonatorClick}
                      style={styles.createDonatorButton}
                    >
                      {t('items.form.new_donator_option')}
                    </Button>
                  </>
                )
              }}
            >
              {donators.map(function (donator) {
                return (
                  <Select.Option key={donator.id} value={donator.id}>
                    <Space size="small">
                      {donator.has_logo && (
                        <DonatorLogoAvatar
                          donatorId={donator.id}
                          hasLogo={donator.has_logo}
                          size={16}
                        />
                      )}
                      {donator.name}
                    </Space>
                  </Select.Option>
                )
              })}
            </Select>
          </Form.Item>
        </Col>
      </Row>

      <Row gutter={16}>
        <Col xs={24} sm={12}>
          <Form.Item
            label={
              <>
                {t('items.form.raffle_start_label')} {help.raffleStart}
              </>
            }
            name="raffle_start_day"
            rules={[{ required: true, message: t('items.form.raffle_start_required') }]}
          >
            <InputNumber min={1} max={24} style={styles.fullWidthField} />
          </Form.Item>
        </Col>
        <Col xs={24} sm={12}>
          <Form.Item
            label={
              <>
                {t('items.form.raffle_end_label')} {help.raffleEnd}
              </>
            }
            name="raffle_end_day"
            rules={[{ required: true, message: t('items.form.raffle_end_required') }]}
          >
            <InputNumber min={1} max={24} style={styles.fullWidthField} />
          </Form.Item>
        </Col>
      </Row>

      <Row gutter={16}>
        <Col xs={24} sm={12}>
          <Form.Item
            label={
              <>
                {t('items.form.unit_price_label')} {help.unitPrice}
              </>
            }
            name="unit_price"
            rules={[
              { required: true, message: t('items.form.unit_price_required') },
              {
                /**
                 * Reject negative unit prices.
                 * @param _ - Unused rule object (antd validator signature).
                 * @param value - Current unit price field value.
                 * @returns A promise resolving if the price is valid, rejecting otherwise.
                 */
                validator: (_, value) =>
                  value < 0
                    ? Promise.reject(new Error(t('errors.item.unit_price_negative')))
                    : Promise.resolve(),
              },
            ]}
          >
            <InputNumber
              precision={2}
              style={styles.fullWidthField}
              prefix={symbolPosition === 'prefix' ? symbol : undefined}
              suffix={symbolPosition === 'suffix' ? symbol : undefined}
              parser={parsePrice}
              formatter={formatPrice}
              decimalSeparator={decimalSeparator}
            />
          </Form.Item>
        </Col>
      </Row>

      <Form.Item label={t('items.form.notes_label')} name="notes">
        <TextArea rows={3} placeholder={t('items.form.notes_placeholder')} maxLength={5000} />
      </Form.Item>
    </>
  )
}

export default ItemFormFields
