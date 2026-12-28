/**
 * PendingRequestsCard Component
 * Counts of open customer requests awaiting organizer review (HAP-44), with
 * a shortcut to the draw tab filtered to open change requests.
 */

import { useTranslation } from 'react-i18next'
import { Button, Card, Col, Row, Statistic } from 'antd'
import { EyeOutlined } from '@ant-design/icons'
import { requestPendingChangeRequestsView } from '@shared/utils'

/** Props for {@link PendingRequestsCard}. */
export interface PendingRequestsCardProps {
  pendingChangeRequests: number
  pendingContactChanges: number
}

/**
 * Renders open change-request and contact-change counts.
 * @param props - Component props.
 * @param props.pendingChangeRequests - Assignments with an open delivery-method/address request.
 * @param props.pendingContactChanges - Customers with an open contact change.
 * @returns The card.
 */
export function PendingRequestsCard({
  pendingChangeRequests,
  pendingContactChanges,
}: PendingRequestsCardProps) {
  const { t } = useTranslation('shared')

  return (
    <Card title={t('dashboard.pending_requests.title')}>
      <Row gutter={[16, 16]} align="middle">
        <Col xs={24} sm={12}>
          <Statistic
            title={t('dashboard.pending_requests.change_requests')}
            value={pendingChangeRequests}
          />
          {pendingChangeRequests > 0 && (
            <Button icon={<EyeOutlined />} onClick={requestPendingChangeRequestsView}>
              {t('dashboard.pending_requests.show')}
            </Button>
          )}
        </Col>
        <Col xs={24} sm={12}>
          <Statistic
            title={t('dashboard.pending_requests.contact_changes')}
            value={pendingContactChanges}
          />
        </Col>
      </Row>
    </Card>
  )
}

export default PendingRequestsCard
