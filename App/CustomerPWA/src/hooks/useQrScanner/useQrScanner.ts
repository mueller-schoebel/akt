/**
 * useQrScanner Hook
 *
 * Streams the rear camera into a `<video>` element and repeatedly decodes
 * its frames for a QR code (HAP-48). Each decoded string goes to
 * `onDetect`; returning `true` from it stops scanning (e.g. once the
 * content is a recognizable claim code), `false` keeps looking. The camera
 * is always released when scanning stops, is disabled, or unmounts.
 */

import { useEffect, useRef, useState, type RefObject } from 'react'
import { createQrDecoder } from '../../utils/createQrDecoder'

/** Lifecycle state of the camera scanner. */
export type QrScannerStatus =
  | 'idle'
  | 'starting'
  | 'scanning'
  | 'detected'
  | 'denied'
  | 'unsupported'
  | 'error'

/** Options for {@link useQrScanner}. */
export interface UseQrScannerOptions {
  enabled: boolean
  onDetect: (raw: string) => boolean
}

/** Return value of {@link useQrScanner}. */
export interface UseQrScannerResult {
  status: QrScannerStatus
}

// ~8 decode attempts per second: fast enough to feel instant, slow enough
// not to peg the CPU of a phone held over a ticket.
const SCAN_INTERVAL_MS = 125

/**
 * Maps a `getUserMedia` failure to a scanner status.
 * @param error - The rejection reason.
 * @returns `'denied'` for a refused permission, `'unsupported'` for no camera, else `'error'`.
 */
function statusForCameraError(error: unknown): QrScannerStatus {
  // Read `name` structurally: `DOMException` doesn't extend `Error` in every engine.
  const name = typeof error === 'object' && error !== null && 'name' in error ? String(error.name) : ''
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'denied'
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'unsupported'
  return 'error'
}

/**
 * Scans QR codes from the camera into `videoRef` while `enabled`.
 * @param videoRef - Ref to the `<video>` element that shows the camera preview.
 * @param options - Scanner options.
 * @param options.enabled - Whether the camera should be running.
 * @param options.onDetect - Receives each decoded string; return `true` to stop scanning.
 * @returns The scanner's current status.
 */
export function useQrScanner(
  videoRef: RefObject<HTMLVideoElement | null>,
  { enabled, onDetect }: UseQrScannerOptions
): UseQrScannerResult {
  const [status, setStatus] = useState<QrScannerStatus>('idle')
  const onDetectRef = useRef(onDetect)
  onDetectRef.current = onDetect

  useEffect(() => {
    if (!enabled) {
      setStatus('idle')
      return
    }
    const video = videoRef.current
    // `mediaDevices` is undefined outside a secure context (plain HTTP).
    if (!video || !navigator.mediaDevices?.getUserMedia) {
      setStatus('unsupported')
      return
    }

    let cancelled = false
    let stream: MediaStream | null = null
    let timer: ReturnType<typeof setTimeout> | undefined

    /** Stops the decode loop and releases every camera track. */
    const stopCamera = () => {
      clearTimeout(timer)
      stream?.getTracks().forEach((track) => track.stop())
      stream = null
      video.srcObject = null
    }

    /** Opens the camera, attaches it to the video, and starts the decode loop. */
    const start = async () => {
      setStatus('starting')
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: 'environment' },
          audio: false,
        })
        if (cancelled) {
          stopCamera()
          return
        }
        video.srcObject = stream
        await video.play()
        const decode = await createQrDecoder()
        if (cancelled) {
          stopCamera()
          return
        }
        setStatus('scanning')

        /** Decodes one frame, then schedules the next unless a code was accepted. */
        const tick = async () => {
          if (cancelled) return
          const raw = await decode(video).catch(() => null)
          if (cancelled) return
          if (raw && onDetectRef.current(raw)) {
            stopCamera()
            setStatus('detected')
            return
          }
          timer = setTimeout(tick, SCAN_INTERVAL_MS)
        }
        void tick()
      } catch (error) {
        stopCamera()
        if (!cancelled) setStatus(statusForCameraError(error))
      }
    }
    void start()

    return () => {
      cancelled = true
      stopCamera()
    }
  }, [enabled, videoRef])

  return { status }
}
