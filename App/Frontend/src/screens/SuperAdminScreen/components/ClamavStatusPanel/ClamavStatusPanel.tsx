/**
 * ClamavStatusPanel Component
 * Super Admin panel showing the ClamAV virus scanner status with the diagnosed
 * reason and start/restart controls. Polls until the scanner is ok after an action.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Alert, App, Button, Card, Popconfirm, Space, Tag, Typography } from 'antd'
import { PlayCircleOutlined, ReloadOutlined } from '@ant-design/icons'
import { systemHealthService } from '@shared/services/systemHealth/systemHealthService'
import { translateApiError } from '@shared/utils'
import type { ClamavReason, ClamavState, ClamavStatus } from '@shared/types'
import * as styles from './ClamavStatusPanel.styles'

const POLL_INTERVAL_MS = 3000

const STATE_COLOR: Record<ClamavState, string> = {
  ok: 'success',
  starting: 'processing',
  down: 'error',
  unknown: 'default',
}

// Static key maps (instead of template-literal keys) so lint:i18n and i18n-ally can see every key.
const STATE_LABEL_KEYS: Record<ClamavState, string> = {
  ok: 'clamav_status.state.ok',
  starting: 'clamav_status.state.starting',
  down: 'clamav_status.state.down',
  unknown: 'clamav_status.state.unknown',
}

const REASON_LABEL_KEYS: Record<NonNullable<ClamavReason>, string> = {
  container_missing: 'clamav_status.reason.container_missing',
  container_stopped: 'clamav_status.reason.container_stopped',
  unhealthy: 'clamav_status.reason.unhealthy',
  scanner_unreachable: 'clamav_status.reason.scanner_unreachable',
  docker_unavailable: 'clamav_status.reason.docker_unavailable',
}

type ClamavAction = 'start' | 'restart'

/**
 * ClamavStatusPanel - shows ClamAV status/reason and lets a Super Admin start or restart it.
 * @returns The ClamAV status panel.
 */
export function ClamavStatusPanel() {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()
  const [status, setStatus] = useState<ClamavStatus | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [busyAction, setBusyAction] = useState<ClamavAction | null>(null)
  const [polling, setPolling] = useState(false)
  const mounted = useRef(true)
  // `t` is not referentially stable across i18n re-renders; keep it in a ref so
  // `refresh` stays stable and the load/poll effects do not re-run (extra GETs).
  const tRef = useRef(t)
  tRef.current = t
  // At most one status request in flight: a slow poll (>3 s) makes the interval
  // skip its tick instead of stacking a second request that could land out of order.
  const inFlight = useRef(false)
  // Bumped whenever a start/restart answer is applied. A status request only
  // writes state if no newer answer arrived after it was issued, so a poll that
  // was already in flight cannot overwrite the action's (newer) status.
  const generation = useRef(0)

  const refresh = useCallback(async () => {
    if (inFlight.current) return
    inFlight.current = true
    const issuedIn = generation.current
    try {
      const next = await systemHealthService.getClamavStatus()
      if (!mounted.current || issuedIn !== generation.current) return
      setStatus(next)
      setLoadError(null)
      if (next.state === 'ok') setPolling(false)
    } catch (error: unknown) {
      if (mounted.current && issuedIn === generation.current)
        setLoadError(translateApiError(error, tRef.current('clamav_status.load_error')))
    } finally {
      inFlight.current = false
    }
  }, [])

  useEffect(() => {
    mounted.current = true
    refresh()
    return () => {
      mounted.current = false
    }
  }, [refresh])

  useEffect(() => {
    if (!polling) return undefined
    const id = setInterval(refresh, POLL_INTERVAL_MS)
    return () => clearInterval(id)
  }, [polling, refresh])

  /**
   * Runs a start/restart action and begins polling for the result.
   * @param kind - Which action is running (drives the disabled/loading state).
   * @param action - The service call to run.
   */
  const run = async (kind: ClamavAction, action: () => Promise<ClamavStatus>) => {
    setBusyAction(kind)
    try {
      const next = await action()
      if (!mounted.current) return
      // Invalidate every status request issued before this answer.
      generation.current += 1
      setStatus(next)
      setLoadError(null)
      setPolling(next.state !== 'ok')
      message.success(t('clamav_status.action_success'))
    } catch (error: unknown) {
      message.error(translateApiError(error, t('clamav_status.action_error')))
    } finally {
      if (mounted.current) setBusyAction(null)
    }
  }

  // Only a failed first load replaces the card; a transient poll failure
  // keeps the previously loaded status and controls.
  if (!status && loadError) {
    return <Alert title={loadError} type="error" showIcon style={styles.alert} />
  }
  if (!status) return null

  const busy = busyAction !== null
  const canStart = status.state === 'down' || status.state === 'unknown'
  const canRestart = status.state !== 'starting' && status.state !== 'unknown'

  return (
    <Card title={t('clamav_status.title')} style={styles.card}>
      <Space orientation="vertical" size="small">
        <Tag color={STATE_COLOR[status.state]}>{t(STATE_LABEL_KEYS[status.state])}</Tag>
        {status.reason && (
          <Typography.Text type="secondary">{t(REASON_LABEL_KEYS[status.reason])}</Typography.Text>
        )}
        <Space>
          {canStart && (
            <Button
              icon={<PlayCircleOutlined />}
              loading={busyAction === 'start'}
              disabled={busy}
              onClick={() => run('start', systemHealthService.startClamav)}
            >
              {t('clamav_status.start')}
            </Button>
          )}
          {canRestart && (
            <Popconfirm
              title={t('clamav_status.restart_confirm_title')}
              onConfirm={() => run('restart', systemHealthService.restartClamav)}
              disabled={busy}
            >
              <Button icon={<ReloadOutlined />} loading={busyAction === 'restart'} disabled={busy}>
                {t('clamav_status.restart')}
              </Button>
            </Popconfirm>
          )}
        </Space>
      </Space>
    </Card>
  )
}
