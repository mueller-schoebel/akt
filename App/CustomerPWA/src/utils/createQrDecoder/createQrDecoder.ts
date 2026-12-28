/**
 * Creates a function that reads a QR code from the current frame of a
 * `<video>` element (HAP-48).
 *
 * Prefers the browser's native `BarcodeDetector` (Chrome/Android). iOS
 * Safari and Firefox don't ship it, so those fall back to `jsqr`, loaded
 * on demand as its own chunk so visitors who never scan don't download it.
 * `jsqr` runs on the main thread with no worker or `eval`, which keeps it
 * compatible with the PWA's `script-src 'self'` CSP.
 */

/** Reads the first QR code visible in `video`'s current frame, if any. */
export type QrDecoder = (video: HTMLVideoElement) => Promise<string | null>

interface BarcodeDetectorInstance {
  detect(source: HTMLVideoElement): Promise<Array<{ rawValue: string }>>
}

interface BarcodeDetectorConstructor {
  new (options: { formats: string[] }): BarcodeDetectorInstance
  getSupportedFormats?: () => Promise<string[]>
}

// Frames are downscaled to this width before jsqr runs — a 1080p frame
// is far more pixels than a ticket-sized QR code needs and noticeably
// slows scanning on low-end phones.
const MAX_FALLBACK_FRAME_WIDTH = 640

/**
 * Returns the native `BarcodeDetector` constructor if it supports QR codes.
 * @returns The constructor, or `null` if unavailable.
 */
async function getNativeDetector(): Promise<BarcodeDetectorConstructor | null> {
  const Detector = (globalThis as { BarcodeDetector?: BarcodeDetectorConstructor }).BarcodeDetector
  if (!Detector) return null
  try {
    const formats = await Detector.getSupportedFormats?.()
    return !formats || formats.includes('qr_code') ? Detector : null
  } catch {
    return null
  }
}

/**
 * Creates the best available QR decoder for this browser.
 * @returns A decoder reading one frame per call.
 */
export async function createQrDecoder(): Promise<QrDecoder> {
  const Detector = await getNativeDetector()
  if (Detector) {
    const detector = new Detector({ formats: ['qr_code'] })
    return async (video) => (await detector.detect(video))[0]?.rawValue ?? null
  }

  const { default: jsQR } = await import('jsqr')
  const canvas = document.createElement('canvas')
  const context = canvas.getContext('2d', { willReadFrequently: true })

  return async (video) => {
    if (!context || !video.videoWidth || !video.videoHeight) return null
    const scale = Math.min(1, MAX_FALLBACK_FRAME_WIDTH / video.videoWidth)
    canvas.width = Math.round(video.videoWidth * scale)
    canvas.height = Math.round(video.videoHeight * scale)
    context.drawImage(video, 0, 0, canvas.width, canvas.height)
    const frame = context.getImageData(0, 0, canvas.width, canvas.height)
    return jsQR(frame.data, frame.width, frame.height, { inversionAttempts: 'dontInvert' })?.data ?? null
  }
}
