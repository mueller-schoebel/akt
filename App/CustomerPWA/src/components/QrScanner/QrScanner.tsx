/**
 * QrScanner Component
 *
 * Live camera preview with a sighting frame that reads QR codes via
 * {@link useQrScanner} (HAP-48). It knows nothing about claim codes: every
 * decoded string goes to `onDetect`, which decides whether to accept it.
 * The camera starts on mount and is released on unmount or cancel.
 */

import { useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { useQrScanner, type QrScannerStatus } from '../../hooks/useQrScanner'
import { Button } from '../Button'
import * as styles from './QrScanner.styles'

/** Props for {@link QrScanner}. */
export interface QrScannerProps {
  onDetect: (raw: string) => boolean
  onCancel: () => void
}

const STATUS_MESSAGE_KEYS: Partial<Record<QrScannerStatus, string>> = {
  starting: 'claim.scan.starting',
  scanning: 'claim.scan.hint',
}

const STATUS_ERROR_KEYS: Partial<Record<QrScannerStatus, string>> = {
  denied: 'claim.scan.permissionDenied',
  unsupported: 'claim.scan.unsupported',
  error: 'claim.scan.cameraError',
}

/**
 * Renders the camera preview and scanner status.
 * @param props - Component props.
 * @param props.onDetect - Receives each decoded QR string; return `true` to accept it and stop scanning.
 * @param props.onCancel - Called when the visitor stops scanning.
 * @returns The scanner markup.
 */
export function QrScanner({ onDetect, onCancel }: QrScannerProps) {
  const { t } = useTranslation()
  const videoRef = useRef<HTMLVideoElement>(null)
  const { status } = useQrScanner(videoRef, { enabled: true, onDetect })

  const messageKey = STATUS_MESSAGE_KEYS[status]
  const errorKey = STATUS_ERROR_KEYS[status]

  return (
    <div style={styles.wrapper}>
      {!errorKey && (
        <div style={styles.viewport}>
          <video ref={videoRef} style={styles.video} playsInline muted aria-label={t('claim.scan.title')} />
          <div style={styles.frame} aria-hidden="true" />
        </div>
      )}
      {messageKey && (
        <p role="status" style={styles.hint}>
          {t(messageKey)}
        </p>
      )}
      {errorKey && (
        <p role="alert" style={styles.alert}>
          {t(errorKey)}
        </p>
      )}
      <Button type="button" variant="secondary" onClick={onCancel}>
        {t('claim.scan.cancelButton')}
      </Button>
    </div>
  )
}

export default QrScanner
