import { Form, InputNumber, Button, Space, Row, Col } from 'antd'
import type { FormInstance } from 'antd'
import { SaveOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import type { YearMetadataFormData } from '@shared/types'
import { HelpTooltip } from '@components/HelpTooltip'
import * as styles from '../YearMetadataManager.styles'

interface YearMetadataFormProps {
  form: FormInstance
  saving: boolean
  exists: boolean
  onSubmit: (values: YearMetadataFormData) => Promise<void>
  onReset: () => Promise<void>
  t: TFunction
}

/**
 * YearMetadataForm - Presentation form to input metadata.
 * @param props - Component props.
 * @returns React element.
 */
export function YearMetadataForm(props: YearMetadataFormProps) {
  const { form, saving, exists, onSubmit, onReset, t } = props
  return (
    <Form
      form={form}
      layout="vertical"
      onFinish={onSubmit}
      scrollToFirstError={{ behavior: 'smooth', block: 'center' }}
      initialValues={{
        highest_ticket_number: 0,
        max_double_winners: 0,
        max_triple_winners: 0,
      }}
    >
      <Row gutter={16}>
        <Col>
          <Form.Item
            label={
              <>
                {t('year_metadata.highest_ticket_number_label')}{' '}
                <HelpTooltip helpKey="help.yearMetadata.highestTicketNumber" />
              </>
            }
            name="highest_ticket_number"
            rules={[
              { required: true, message: t('year_metadata.highest_ticket_number_required') },
              { type: 'number', min: 0, message: t('year_metadata.validation_min_0') },
            ]}
          >
            <InputNumber
              style={styles.compactNumberField}
              placeholder={t('year_metadata.highest_ticket_number_placeholder')}
              min={0}
              step={100}
            />
          </Form.Item>
        </Col>

        <Col>
          <Form.Item
            label={
              <>
                {t('year_metadata.label_max_double')}{' '}
                <HelpTooltip helpKey="help.yearMetadata.maxDoubleWinners" />
              </>
            }
            name="max_double_winners"
            rules={[
              { required: true, message: t('year_metadata.max_double_winners_required') },
              { type: 'number', min: 0, message: t('year_metadata.validation_min_0') },
            ]}
          >
            <InputNumber
              style={styles.compactNumberField}
              placeholder={t('year_metadata.max_double_winners_placeholder')}
              min={0}
            />
          </Form.Item>
        </Col>

        <Col>
          <Form.Item
            label={
              <>
                {t('year_metadata.label_max_triple')}{' '}
                <HelpTooltip helpKey="help.yearMetadata.maxTripleWinners" />
              </>
            }
            name="max_triple_winners"
            rules={[
              { required: true, message: t('year_metadata.max_triple_winners_required') },
              { type: 'number', min: 0, message: t('year_metadata.validation_min_0') },
            ]}
          >
            <InputNumber
              style={styles.compactNumberField}
              placeholder={t('year_metadata.max_triple_winners_placeholder')}
              min={0}
            />
          </Form.Item>
        </Col>
      </Row>

      <Form.Item>
        <Space>
          <Button
            type="primary"
            htmlType="submit"
            icon={<SaveOutlined />}
            loading={saving}
            size="large"
          >
            {exists ? t('common.update') : t('common.create')}
          </Button>
          {exists && (
            <Button onClick={onReset} disabled={saving} size="large">
              {t('year_metadata.reset_btn')}
            </Button>
          )}
        </Space>
      </Form.Item>
    </Form>
  )
}
